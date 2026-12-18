"""Crossref REST API client for DOI verification and retraction detection."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote, unquote

import httpx

from conjectures_auditor.clients.http_cache import DiskApiCache, HostRateLimiter
from conjectures_auditor.config import AuditorSettings


class CrossrefClient:
    """Resolves DOIs against Crossref and checks update/retraction metadata."""

    BASE_URL = "https://api.crossref.org/works"
    HOST_KEY = "api.crossref.org"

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
            headers={"User-Agent": settings.user_agent},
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
        """Resolve a DOI via Crossref. Returns structured metadata or found=False."""
        clean_doi = self.normalize_doi(doi)
        cache_params = {"doi": clean_doi}
        if self.cache is not None:
            cached = self.cache.get("crossref_doi", cache_params)
            if cached is not None:
                return cached

        self.rate_limiter.wait(self.HOST_KEY, default_rate=5.0)
        url = f"{self.BASE_URL}/{quote(clean_doi, safe='')}"
        try:
            resp = self._client.get(url)
        except httpx.HTTPError as exc:
            return {"found": False, "error": str(exc), "doi": clean_doi}

        if resp.status_code == 404:
            result = {"found": False, "doi": clean_doi, "status_code": 404}
            if self.cache is not None:
                self.cache.set("crossref_doi", cache_params, result)
            return result

        if resp.status_code >= 400:
            return {"found": False, "doi": clean_doi, "status_code": resp.status_code}

        data = resp.json().get("message", {})
        titles = data.get("title") or []
        title = titles[0] if titles else None
        containers = data.get("container-title") or []
        journal = containers[0] if containers else None

        year = self._extract_year(data)
        is_retracted = self._detect_retraction(data, title)

        result = {
            "found": True,
            "doi": data.get("DOI", clean_doi),
            "title": title,
            "journal": journal,
            "year": year,
            "type": data.get("type"),
            "is_retracted": is_retracted,
            "abstract": data.get("abstract"),
            "url": f"https://doi.org/{data.get('DOI', clean_doi)}",
        }
        if self.cache is not None:
            self.cache.set("crossref_doi", cache_params, result)
        return result

    @staticmethod
    def _extract_year(message: dict[str, Any]) -> int | None:
        for field in ("published-print", "published-online", "issued", "created"):
            parts = (message.get(field) or {}).get("date-parts") or []
            if parts and parts[0] and isinstance(parts[0][0], int):
                return parts[0][0]
        return None

    @staticmethod
    def _detect_retraction(message: dict[str, Any], title: str | None) -> bool:
        if title and title.lower().startswith("retracted:"):
            return True
        for upd in message.get("updated-by") or []:
            upd_type = str(upd.get("type", "")).lower()
            label = str(upd.get("label", "")).lower()
            if "retract" in upd_type or "retract" in label:
                return True
        relation = message.get("relation") or {}
        return bool(relation.get("is-retracted-by"))
