"""NCBI Entrez (Biopython) client for PubMed, NCBI Gene, and ClinVar."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote_plus

from Bio import Entrez

from conjectures_auditor.clients.http_cache import DiskApiCache, HostRateLimiter
from conjectures_auditor.config import AuditorSettings


class NcbiEntrezClient:
    """Wraps Biopython Bio.Entrez with persistent caching and NCBI rate limiting."""

    HOST_KEY = "eutils.ncbi.nlm.nih.gov"

    def __init__(
        self,
        settings: AuditorSettings,
        cache: DiskApiCache | None = None,
        rate_limiter: HostRateLimiter | None = None,
    ) -> None:
        self.settings = settings
        self.cache = cache
        self.rate_limiter = rate_limiter or HostRateLimiter(
            {self.HOST_KEY: settings.ncbi_requests_per_second}
        )
        Entrez.email = settings.ncbi_email
        Entrez.tool = settings.tool_name
        if settings.ncbi_api_key:
            Entrez.api_key = settings.ncbi_api_key

    def _wait(self) -> None:
        self.rate_limiter.wait(self.HOST_KEY, default_rate=self.settings.ncbi_requests_per_second)

    # ------------------------------------------------------------------
    # PubMed
    # ------------------------------------------------------------------
    def fetch_pubmed_by_pmid(self, pmid: str) -> dict[str, Any] | None:
        """Fetch full PubMed metadata & abstract for a single PMID via Bio.Entrez."""
        clean_pmid = pmid.strip()
        cache_params = {"pmid": clean_pmid}
        if self.cache is not None:
            cached = self.cache.get("ncbi_pubmed_pmid_v2", cache_params)
            if cached is not None:
                return cached

        self._wait()
        try:
            with Entrez.efetch(db="pubmed", id=clean_pmid, retmode="xml") as handle:
                records = Entrez.read(handle)
        except Exception as exc:
            return {
                "found": False,
                "confirmed_not_found": False,
                "technical_error": True,
                "error": str(exc),
            }

        articles = records.get("PubmedArticle") or []
        if not articles:
            result = {
                "found": False,
                "confirmed_not_found": True,
                "technical_error": False,
            }
            if self.cache is not None:
                self.cache.set("ncbi_pubmed_pmid_v2", cache_params, result)
            return result

        parsed = self._parse_pubmed_article(articles[0])
        parsed["found"] = True
        parsed["confirmed_not_found"] = False
        parsed["technical_error"] = False
        if self.cache is not None:
            self.cache.set("ncbi_pubmed_pmid_v2", cache_params, parsed)
        return parsed

    def fetch_pubmed_by_pmcid(self, pmcid: str) -> dict[str, Any] | None:
        """Resolve a PMCID via PubMed esearch [pmc] + efetch distinguishing 404 vs technical error."""
        clean_pmc = pmcid.strip().upper()
        if not clean_pmc.startswith("PMC"):
            clean_pmc = f"PMC{clean_pmc}"
        cache_params = {"pmcid": clean_pmc}
        if self.cache is not None:
            cached = self.cache.get("ncbi_pubmed_pmcid_v2", cache_params)
            if cached is not None:
                return cached

        self._wait()
        try:
            with Entrez.esearch(db="pubmed", term=f"{clean_pmc}[pmc]", retmax=1) as handle:
                res = Entrez.read(handle)
        except Exception as exc:
            return {
                "found": False,
                "confirmed_not_found": False,
                "technical_error": True,
                "error": str(exc),
            }

        ids = list(res.get("IdList") or [])
        if not ids:
            result = {"found": False, "confirmed_not_found": True, "technical_error": False}
            if self.cache is not None:
                self.cache.set("ncbi_pubmed_pmcid_v2", cache_params, result)
            return result

        fetched = self.fetch_pubmed_by_pmid(str(ids[0]))
        if fetched and fetched.get("found") and self.cache is not None:
            self.cache.set("ncbi_pubmed_pmcid_v2", cache_params, fetched)
        return fetched

    def search_pubmed(self, query: str, retmax: int = 8) -> list[dict[str, Any]]:
        """Search PubMed and return parsed metadata + abstracts for top hits."""
        cache_params = {"query": query, "retmax": retmax}
        if self.cache is not None:
            cached = self.cache.get("ncbi_pubmed_search", cache_params)
            if cached is not None:
                return cached

        self._wait()
        try:
            with Entrez.esearch(db="pubmed", term=query, retmax=retmax, sort="relevance") as handle:
                search_res = Entrez.read(handle)
        except Exception:
            return []

        id_list = list(search_res.get("IdList") or [])
        if not id_list:
            if self.cache is not None:
                self.cache.set("ncbi_pubmed_search", cache_params, [])
            return []

        self._wait()
        try:
            with Entrez.efetch(db="pubmed", id=",".join(id_list), retmode="xml") as handle:
                records = Entrez.read(handle)
        except Exception:
            return []

        parsed = [self._parse_pubmed_article(art) for art in (records.get("PubmedArticle") or [])]
        if self.cache is not None:
            self.cache.set("ncbi_pubmed_search", cache_params, parsed)
        return parsed

    @staticmethod
    def _parse_pubmed_article(article: dict[str, Any]) -> dict[str, Any]:
        medline = article.get("MedlineCitation") or {}
        pmid = str(medline.get("PMID", ""))
        art = medline.get("Article") or {}
        raw_title = str(art.get("ArticleTitle") or "Untitled")
        title = re.sub(r"<[^>]+>", "", raw_title).strip().rstrip(".")
        journal = str((art.get("Journal") or {}).get("Title") or "")

        year: int | None = None
        pub_date = ((art.get("Journal") or {}).get("JournalIssue") or {}).get("PubDate") or {}
        if pub_date.get("Year") and str(pub_date["Year"]).isdigit():
            year = int(pub_date["Year"])
        elif pub_date.get("MedlineDate"):
            digits = "".join(ch for ch in str(pub_date["MedlineDate"])[:4] if ch.isdigit())
            if len(digits) == 4:
                year = int(digits)

        abstract_parts = (art.get("Abstract") or {}).get("AbstractText") or []
        abstract = " ".join(str(p) for p in abstract_parts)

        pub_types = [str(pt).lower() for pt in (art.get("PublicationTypeList") or [])]
        is_retracted = (
            any("retracted publication" in pt for pt in pub_types)
            or title.lower().startswith("retracted:")
        )

        doi: str | None = None
        pmcid: str | None = None
        article_ids = (article.get("PubmedData") or {}).get("ArticleIdList") or []
        for aid in article_ids:
            id_type = getattr(aid, "attributes", {}).get("IdType")
            if id_type == "doi":
                doi = str(aid)
            elif id_type == "pmc":
                pmcid = str(aid)

        authors_list = art.get("AuthorList") or []
        author_names: list[str] = []
        for au in authors_list[:4]:
            last = au.get("LastName")
            init = au.get("Initials")
            if last:
                author_names.append(f"{last} {init}".strip() if init else str(last))
        authors = ", ".join(author_names) + (" et al." if len(authors_list) > 4 else "")

        return {
            "source": "pubmed",
            "pmid": pmid or None,
            "pmcid": pmcid,
            "doi": doi,
            "title": title,
            "journal": journal or None,
            "year": year,
            "authors": authors or None,
            "abstract": abstract,
            "is_preprint": False,
            "is_retracted": is_retracted,
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else "",
        }

    # ------------------------------------------------------------------
    # NCBI Gene
    # ------------------------------------------------------------------
    def lookup_gene(
        self,
        *,
        gene_symbol: str | None = None,
        ncbi_gene_id: str | None = None,
        organism: str | None = None,
    ) -> dict[str, Any] | None:
        """Resolve an official gene record in NCBI Gene via Bio.Entrez."""
        cache_params = {
            "gene_symbol": gene_symbol,
            "ncbi_gene_id": ncbi_gene_id,
            "organism": organism,
        }
        if self.cache is not None:
            cached = self.cache.get("ncbi_gene", cache_params)
            if cached is not None:
                return cached if cached.get("found") else None

        gene_id = ncbi_gene_id
        if not gene_id:
            if not gene_symbol:
                return None
            term = f"{gene_symbol}[Gene Name]"
            if organism:
                short_org = " ".join(organism.split()[:2])
                term = f'{term} AND "{short_org}"[Organism]'
            self._wait()
            try:
                with Entrez.esearch(db="gene", term=term, retmax=5) as handle:
                    res = Entrez.read(handle)
            except Exception:
                return None
            ids = list(res.get("IdList") or [])
            if not ids:
                if self.cache is not None:
                    self.cache.set("ncbi_gene", cache_params, {"found": False})
                return None
            gene_id = str(ids[0])

        self._wait()
        try:
            with Entrez.esummary(db="gene", id=gene_id, retmode="xml") as handle:
                summary_res = Entrez.read(handle)
        except Exception:
            return None

        docs = (summary_res.get("DocumentSummarySet") or {}).get("DocumentSummary") or []
        if not docs:
            if self.cache is not None:
                self.cache.set("ncbi_gene", cache_params, {"found": False})
            return None

        doc = docs[0]
        parsed = {
            "found": True,
            "ncbi_gene_id": str(gene_id),
            "ncbi_official_symbol": str(doc.get("Name") or "") or None,
            "ncbi_description": str(doc.get("Description") or "") or None,
            "ncbi_gene_type": str(doc.get("GeneType") or "") or None,
            "ncbi_chromosome": str(doc.get("Chromosome") or "") or None,
            "ncbi_summary": str(doc.get("Summary") or "") or None,
            "ncbi_gene_url": f"https://www.ncbi.nlm.nih.gov/gene/{gene_id}",
        }
        if self.cache is not None:
            self.cache.set("ncbi_gene", cache_params, parsed)
        return parsed

    # ------------------------------------------------------------------
    # ClinVar (Human Clinical Variants)
    # ------------------------------------------------------------------
    def lookup_clinvar(self, gene_symbol: str, max_details: int = 20) -> dict[str, Any]:
        """Query ClinVar via Bio.Entrez for pathogenic / likely pathogenic variants in a human gene."""
        symbol = gene_symbol.strip()
        cache_params = {"gene_symbol": symbol, "max_details": max_details}
        if self.cache is not None:
            cached = self.cache.get("ncbi_clinvar", cache_params)
            if cached is not None:
                return cached

        search_url = f"https://www.ncbi.nlm.nih.gov/clinvar/?term={quote_plus(symbol)}%5Bgene%5D"

        def _count_term(term: str) -> tuple[int, list[str]]:
            self._wait()
            try:
                with Entrez.esearch(db="clinvar", term=term, retmax=max_details) as handle:
                    res = Entrez.read(handle)
                return int(res.get("Count", 0)), [str(i) for i in (res.get("IdList") or [])]
            except Exception:
                return 0, []

        total_count, _ = _count_term(f"{symbol}[Gene Name]")
        path_count, path_ids = _count_term(
            f'{symbol}[Gene Name] AND "pathogenic"[Clinical Significance]'
        )
        likely_count, likely_ids = _count_term(
            f'{symbol}[Gene Name] AND "likely pathogenic"[Clinical Significance]'
        )
        vus_count, _ = _count_term(
            f'{symbol}[Gene Name] AND "uncertain significance"[Clinical Significance]'
        )

        inspect_ids = (path_ids + likely_ids)[:10]
        conditions: list[str] = []
        if inspect_ids:
            self._wait()
            try:
                with Entrez.esummary(
                    db="clinvar", id=",".join(inspect_ids), retmode="xml"
                ) as handle:
                    clin_summary = Entrez.read(handle)
                docs = (clin_summary.get("DocumentSummarySet") or {}).get("DocumentSummary") or []
                seen: set[str] = set()
                for doc in docs:
                    trait_sets = list(doc.get("trait_set") or [])
                    germ = doc.get("germline_classification") or {}
                    if isinstance(germ, dict):
                        trait_sets.extend(germ.get("trait_set") or [])
                    for trait in trait_sets:
                        name = str(trait.get("trait_name") or "").strip()
                        if (
                            name
                            and name.lower() not in {"not provided", "not specified", "see cases"}
                            and name not in seen
                        ):
                            seen.add(name)
                            conditions.append(name)
            except Exception:
                pass

        result = {
            "applicable": True,
            "gene_symbol": symbol,
            "total_clinvar_records": total_count,
            "pathogenic_count": path_count,
            "likely_pathogenic_count": likely_count,
            "vus_count": vus_count,
            "associated_conditions": conditions[:12],
            "sample_variant_ids": inspect_ids[:8],
            "clinvar_search_url": search_url,
        }
        if self.cache is not None:
            self.cache.set("ncbi_clinvar", cache_params, result)
        return result
