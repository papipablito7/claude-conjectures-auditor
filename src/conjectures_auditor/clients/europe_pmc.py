"""Europe PMC REST API client for peer-reviewed articles, preprints (bioRxiv/medRxiv), and PMCIDs."""

from __future__ import annotations

import re
from typing import Any

import httpx

from conjectures_auditor.clients.http_cache import DiskApiCache, HostRateLimiter
from conjectures_auditor.config import AuditorSettings


class EuropePmcClient:
    """Queries Europe PMC REST API (free, no API key, includes preprints and citation counts)."""

    SEARCH_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
    HOST_KEY = "www.ebi.ac.uk"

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

    def search(self, query: str, page_size: int = 10) -> list[dict[str, Any]]:
        """Execute a Europe PMC search returning normalized article/preprint dicts."""
        cache_params = {"query": query, "page_size": page_size}
        if self.cache is not None:
            cached = self.cache.get("epmc_search", cache_params)
            if cached is not None:
                return cached

        self.rate_limiter.wait(self.HOST_KEY, default_rate=5.0)
        try:
            resp = self._client.get(
                self.SEARCH_URL,
                params={
                    "query": query,
                    "format": "json",
                    "resultType": "core",
                    "pageSize": page_size,
                    "sort": "CITED desc",
                },
            )
            resp.raise_for_status()
            payload = resp.json()
        except (httpx.HTTPError, ValueError):
            return []

        raw_results = (payload.get("resultList") or {}).get("result") or []
        parsed = [self._normalize_item(item) for item in raw_results]

        if self.cache is not None:
            self.cache.set("epmc_search", cache_params, parsed)
        return parsed

    def lookup_identifier(
        self,
        *,
        pmid: str | None = None,
        pmcid: str | None = None,
        doi: str | None = None,
    ) -> dict[str, Any] | None:
        """Resolve an exact PMID, PMCID, or DOI via Europe PMC."""
        if pmid:
            query = f"EXT_ID:{pmid.strip()} AND SRC:MED"
        elif pmcid:
            clean_pmc = pmcid.strip().upper()
            if not clean_pmc.startswith("PMC"):
                clean_pmc = f"PMC{clean_pmc}"
            query = f"PMCID:{clean_pmc}"
        elif doi:
            clean_doi = doi.strip().replace("https://doi.org/", "").replace("http://doi.org/", "")
            query = f'DOI:"{clean_doi}"'
        else:
            return None

        results = self.search(query, page_size=3)
        return results[0] if results else None

    @staticmethod
    def _normalize_item(item: dict[str, Any]) -> dict[str, Any]:
        src = str(item.get("source", ""))
        pmid = item.get("pmid")
        pmcid = item.get("pmcid")
        doi = item.get("doi")
        is_preprint = src.upper() == "PPR" or "biorxiv" in str(item.get("bookOrReportDetails", "")).lower()

        pub_types_raw = (item.get("pubTypeList") or {}).get("pubType") or []
        pub_types = [str(pt).lower() for pt in pub_types_raw]
        raw_title = str(item.get("title") or "Untitled")
        title = re.sub(r"<[^>]+>", "", raw_title).strip()
        is_retracted = (
            any("retracted" in pt for pt in pub_types)
            or title.lower().startswith("retracted:")
        )

        if pmid:
            url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
        elif pmcid:
            url = f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/"
        elif doi:
            url = f"https://doi.org/{doi}"
        else:
            ext_id = item.get("id", "")
            url = f"https://europepmc.org/article/{src}/{ext_id}"

        journal = (
            (item.get("journalInfo") or {}).get("journal", {}).get("title")
            or item.get("journalTitle")
            or ("bioRxiv / Preprint" if is_preprint else None)
        )
        year_raw = item.get("pubYear")
        year = int(year_raw) if year_raw and str(year_raw).isdigit() else None

        return {
            "source": "europe_pmc",
            "title": str(title).rstrip("."),
            "journal": journal,
            "year": year,
            "authors": item.get("authorString"),
            "pmid": str(pmid) if pmid else None,
            "pmcid": str(pmcid) if pmcid else None,
            "doi": str(doi) if doi else None,
            "abstract": item.get("abstractText") or "",
            "is_preprint": is_preprint,
            "is_retracted": is_retracted,
            "cited_by_count": item.get("citedByCount"),
            "url": url,
        }
