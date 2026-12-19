"""OpenAlex REST API client for multidisciplinary DOI resolution, retraction checks, and prior art."""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import quote, unquote

import httpx

from conjectures_auditor.clients.http_cache import DiskApiCache, HostRateLimiter
from conjectures_auditor.config import AuditorSettings


class OpenAlexClient:
    """Queries OpenAlex (250M+ multidisciplinary scientific works, free, no API key required)."""

    BASE_URL = "https://api.openalex.org/works"
    HOST_KEY = "api.openalex.org"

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
    def _reconstruct_abstract(inverted_index: dict[str, list[int]] | None) -> str:
        if not inverted_index or not isinstance(inverted_index, dict):
            return ""
        positions: list[tuple[int, str]] = []
        for word, idxs in inverted_index.items():
            for idx in idxs:
                positions.append((idx, word))
        positions.sort(key=lambda pair: pair[0])
        return " ".join(word for _, word in positions)[:2500]

    def lookup_doi(self, doi: str) -> dict[str, Any]:
        """Resolve a DOI against OpenAlex with retry distinguishing 404 vs technical error."""
        clean_doi = unquote(doi.strip()).replace("https://doi.org/", "").replace("http://doi.org/", "")
        cache_params = {"doi": clean_doi}
        if self.cache is not None:
            cached = self.cache.get("openalex_doi", cache_params)
            if cached is not None:
                return cached

        url = f"{self.BASE_URL}/https://doi.org/{quote(clean_doi, safe='')}"
        params = {"mailto": self.settings.ncbi_email}
        last_error: str | None = None

        for attempt in range(3):
            self.rate_limiter.wait(self.HOST_KEY, default_rate=7.0)
            try:
                resp = self._client.get(url, params=params)
                if resp.status_code == 404:
                    result = {
                        "found": False,
                        "confirmed_not_found": True,
                        "technical_error": False,
                        "doi": clean_doi,
                        "status_code": 404,
                    }
                    if self.cache is not None:
                        self.cache.set("openalex_doi", cache_params, result)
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

                work = resp.json()
                parsed = self._parse_work(work, clean_doi)
                if self.cache is not None:
                    self.cache.set("openalex_doi", cache_params, parsed)
                return parsed
            except (httpx.HTTPError, ValueError) as exc:
                last_error = str(exc)
                time.sleep(0.7 * (attempt + 1))

        return {
            "found": False,
            "confirmed_not_found": False,
            "technical_error": True,
            "error": last_error or "Unknown OpenAlex error",
            "doi": clean_doi,
        }

    def search_works(self, query: str, per_page: int = 5) -> list[dict[str, Any]]:
        """Search OpenAlex works across all scientific disciplines (incl. physics/MRI/biology)."""
        cache_params = {"query": query, "per_page": per_page}
        if self.cache is not None:
            cached = self.cache.get("openalex_search", cache_params)
            if cached is not None:
                return cached

        self.rate_limiter.wait(self.HOST_KEY, default_rate=7.0)
        try:
            resp = self._client.get(
                self.BASE_URL,
                params={
                    "search": query,
                    "per-page": per_page,
                    "mailto": self.settings.ncbi_email,
                },
            )
            resp.raise_for_status()
            items = resp.json().get("results") or []
            parsed = [self._parse_work(w) for w in items]
            if self.cache is not None:
                self.cache.set("openalex_search", cache_params, parsed)
            return parsed
        except (httpx.HTTPError, ValueError):
            return []

    def _parse_work(self, work: dict[str, Any], fallback_doi: str | None = None) -> dict[str, Any]:
        raw_doi = str(work.get("doi") or "").replace("https://doi.org/", "").strip() or fallback_doi
        ids = work.get("ids") or {}
        pmid_raw = str(ids.get("pmid") or "")
        pmid = pmid_raw.rstrip("/").split("/")[-1] if pmid_raw else None
        pmcid_raw = str(ids.get("pmcid") or "")
        pmcid = pmcid_raw.rstrip("/").split("/")[-1].upper() if pmcid_raw else None

        primary_loc = work.get("primary_location") or {}
        source_obj = primary_loc.get("source") or {}
        journal = source_obj.get("display_name")

        work_type = str(work.get("type") or "").lower()
        is_preprint = work_type == "preprint" or "biorxiv" in str(journal or "").lower()
        has_erratum = work_type in ("erratum", "correction")
        is_retracted = bool(work.get("is_retracted"))

        authors_list = work.get("authorships") or []
        author_names = [
            str((a.get("author") or {}).get("display_name") or "")
            for a in authors_list[:4]
            if (a.get("author") or {}).get("display_name")
        ]
        authors = ", ".join(author_names) + (" et al." if len(authors_list) > 4 else "")

        url = (
            f"https://doi.org/{raw_doi}"
            if raw_doi
            else (primary_loc.get("landing_page_url") or work.get("id") or "")
        )

        return {
            "found": True,
            "confirmed_not_found": False,
            "technical_error": False,
            "source": "openalex",
            "registry": "openalex",
            "title": str(work.get("title") or "Untitled").rstrip("."),
            "journal": journal,
            "year": work.get("publication_year"),
            "authors": authors or None,
            "pmid": pmid if pmid and pmid.isdigit() else None,
            "pmcid": pmcid if pmcid and pmcid.startswith("PMC") else None,
            "doi": raw_doi,
            "abstract": self._reconstruct_abstract(work.get("abstract_inverted_index")),
            "is_preprint": is_preprint,
            "is_retracted": is_retracted,
            "has_erratum": has_erratum,
            "cited_by_count": work.get("cited_by_count"),
            "url": url,
        }
