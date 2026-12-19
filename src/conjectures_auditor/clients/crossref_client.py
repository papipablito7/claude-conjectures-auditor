"""Crossref REST API client for DOI verification, erratum detection, and retraction checks."""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import quote, unquote

import httpx

from conjectures_auditor.clients.http_cache import DiskApiCache, HostRateLimiter
from conjectures_auditor.config import AuditorSettings


class CrossrefClient:
    """Resolves DOIs against Crossref and distinguishes 404 vs transient errors, errata, and retractions."""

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
        """Resolve a DOI via Crossref with retries, distinguishing 404 vs technical error."""
        clean_doi = self.normalize_doi(doi)
        cache_params = {"doi": clean_doi}
        if self.cache is not None:
            cached = self.cache.get("crossref_doi_v2", cache_params)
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
                        self.cache.set("crossref_doi_v2", cache_params, result)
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
                        "status_code": resp.status_code,
                    }

                data = resp.json().get("message", {})
                titles = data.get("title") or []
                title = titles[0] if titles else None
                containers = data.get("container-title") or []
                journal = containers[0] if containers else None

                year = self._extract_year(data)
                is_retracted = self._detect_retraction(data, title)
                has_erratum = self._detect_erratum(data)
                is_preprint = str(data.get("type") or "").lower() == "posted-content"

                result = {
                    "found": True,
                    "confirmed_not_found": False,
                    "technical_error": False,
                    "registry": "crossref",
                    "doi": data.get("DOI", clean_doi),
                    "title": title,
                    "journal": journal,
                    "year": year,
                    "type": data.get("type"),
                    "is_retracted": is_retracted,
                    "has_erratum": has_erratum,
                    "is_preprint": is_preprint,
                    "abstract": data.get("abstract") or "",
                    "url": f"https://doi.org/{data.get('DOI', clean_doi)}",
                }
                if self.cache is not None:
                    self.cache.set("crossref_doi_v2", cache_params, result)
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

    @staticmethod
    def _detect_erratum(message: dict[str, Any]) -> bool:
        for upd in message.get("updated-by") or []:
            upd_type = str(upd.get("type", "")).lower()
            label = str(upd.get("label", "")).lower()
            if any(k in upd_type or k in label for k in ("correction", "erratum", "corrigendum")):
                return True
        return False
