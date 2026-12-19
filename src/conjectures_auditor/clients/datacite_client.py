"""DataCite REST API client for doctoral theses, Dryad/Zenodo/OpenNeuro datasets, and institutional DOIs."""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import quote, unquote

import httpx

from conjectures_auditor.clients.http_cache import DiskApiCache, HostRateLimiter
from conjectures_auditor.config import AuditorSettings


class DataCiteClient:
    """Resolves DataCite DOIs (theses, OpenNeuro, Dryad, Zenodo, institutional repositories)."""

    BASE_URL = "https://api.datacite.org/dois"
    HOST_KEY = "api.datacite.org"

    def __init__(
        self,
        settings: AuditorSettings,
        cache: DiskApiCache | None = None,
        rate_limiter: HostRateLimiter | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings
        self.cache = cache
        self.rate_limiter = rate_limiter or HostRateLimiter()
        self._client = http_client or httpx.Client(
            timeout=settings.http_timeout_seconds,
            headers={"User-Agent": settings.user_agent, "Accept": "application/vnd.api+json"},
            follow_redirects=True,
        )

    @staticmethod
    def normalize_doi(doi: str) -> str:
        cleaned = unquote(doi.strip())
        for prefix in ("https://doi.org/", "http://doi.org/", "doi:", "DOI:"):
            if cleaned.startswith(prefix):
                cleaned = cleaned[len(prefix) :]
        return cleaned.strip()

    def lookup_doi(self, doi: str) -> dict[str, Any]:
        """Resolve a DOI via DataCite with retry distinguishing 404 vs transient technical errors."""
        clean_doi = self.normalize_doi(doi)
        cache_params = {"doi": clean_doi}
        if self.cache is not None:
            cached = self.cache.get("datacite_doi", cache_params)
            if cached is not None:
                return cached

        url = f"{self.BASE_URL}/{quote(clean_doi, safe='')}"
        last_error: str | None = None
        last_status: int | None = None

        for attempt in range(3):
            self.rate_limiter.wait(self.HOST_KEY, default_rate=6.0)
            try:
                resp = self._client.get(url)
                last_status = resp.status_code
                if resp.status_code == 404:
                    result = {
                        "found": False,
                        "confirmed_not_found": True,
                        "technical_error": False,
                        "doi": clean_doi,
                        "status_code": 404,
                    }
                    if self.cache is not None:
                        self.cache.set("datacite_doi", cache_params, result)
                    return result
                if resp.status_code in (429, 500, 502, 503, 504):
                    last_error = f"HTTP {resp.status_code}"
                    time.sleep(0.7 * (attempt + 1))
                    continue
                if resp.status_code >= 400:
                    return {
                        "found": False,
                        "confirmed_not_found": False,
                        "technical_error": True,
                        "error": f"HTTP {resp.status_code}",
                        "doi": clean_doi,
                    }

                attrs = (resp.json().get("data") or {}).get("attributes") or {}
                titles = attrs.get("titles") or []
                title = titles[0].get("title") if titles and isinstance(titles[0], dict) else None
                publisher = attrs.get("publisher")
                if isinstance(publisher, dict):
                    publisher = publisher.get("name")
                year = attrs.get("publicationYear")
                year_int = int(year) if year and str(year).isdigit() else None

                descriptions = attrs.get("descriptions") or []
                abstract = " ".join(
                    str(d.get("description") or "")
                    for d in descriptions
                    if isinstance(d, dict) and d.get("description")
                )

                types_obj = attrs.get("types") or {}
                resource_type = str(types_obj.get("resourceTypeGeneral") or "").lower()
                is_preprint = "preprint" in resource_type
                is_retracted = bool(title and str(title).lower().startswith("retracted:"))

                result = {
                    "found": True,
                    "confirmed_not_found": False,
                    "technical_error": False,
                    "registry": "datacite",
                    "doi": attrs.get("doi", clean_doi),
                    "title": title,
                    "journal": str(publisher) if publisher else "DataCite Repository",
                    "year": year_int,
                    "is_preprint": is_preprint,
                    "is_retracted": is_retracted,
                    "has_erratum": False,
                    "abstract": abstract[:2000],
                    "url": f"https://doi.org/{attrs.get('doi', clean_doi)}",
                }
                if self.cache is not None:
                    self.cache.set("datacite_doi", cache_params, result)
                return result
            except (httpx.HTTPError, ValueError) as exc:
                last_error = str(exc)
                time.sleep(0.7 * (attempt + 1))

        return {
            "found": False,
            "confirmed_not_found": False,
            "technical_error": True,
            "error": last_error or f"HTTP {last_status}",
            "doi": clean_doi,
        }
