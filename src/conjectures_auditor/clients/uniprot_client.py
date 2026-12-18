"""UniProtKB REST API client for protein existence, annotation depth, domains, and function."""

from __future__ import annotations

from typing import Any

import httpx

from conjectures_auditor.clients.http_cache import DiskApiCache, HostRateLimiter
from conjectures_auditor.config import AuditorSettings


class UniProtClient:
    """Queries the official UniProtKB REST API (https://rest.uniprot.org/uniprotkb)."""

    BASE_URL = "https://rest.uniprot.org/uniprotkb"
    HOST_KEY = "rest.uniprot.org"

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
            headers={"User-Agent": settings.user_agent, "Accept": "application/json"},
            follow_redirects=True,
        )

    def get_by_accession(self, accession: str) -> dict[str, Any] | None:
        """Retrieve a specific UniProtKB entry by accession."""
        acc = accession.strip()
        cache_params = {"accession": acc}
        if self.cache is not None:
            cached = self.cache.get("uniprot_acc", cache_params)
            if cached is not None:
                return cached if cached.get("found") else None

        self.rate_limiter.wait(self.HOST_KEY, default_rate=5.0)
        try:
            resp = self._client.get(f"{self.BASE_URL}/{acc}.json")
            if resp.status_code == 404:
                if self.cache is not None:
                    self.cache.set("uniprot_acc", cache_params, {"found": False})
                return None
            resp.raise_for_status()
            parsed = self._parse_entry(resp.json())
            parsed["found"] = True
            if self.cache is not None:
                self.cache.set("uniprot_acc", cache_params, parsed)
            return parsed
        except (httpx.HTTPError, ValueError):
            return None

    def search_protein(
        self,
        *,
        gene_symbol: str | None = None,
        protein_name: str | None = None,
        taxonomy_id: int | None = None,
        organism_name: str | None = None,
    ) -> dict[str, Any] | None:
        """Search UniProtKB preferring reviewed Swiss-Prot entries when available."""
        clauses: list[str] = []
        if gene_symbol:
            clauses.append(f"(gene_exact:{gene_symbol} OR gene:{gene_symbol})")
        elif protein_name:
            clauses.append(f'("{protein_name}")')
        else:
            return None

        if taxonomy_id is not None:
            clauses.append(f"organism_id:{taxonomy_id}")
        elif organism_name:
            # Use first two tokens (binomial species) when applicable
            short_org = " ".join(organism_name.split()[:2])
            clauses.append(f'organism_name:"{short_org}"')

        query = " AND ".join(clauses)
        cache_params = {"query": query}
        if self.cache is not None:
            cached = self.cache.get("uniprot_search", cache_params)
            if cached is not None:
                return cached if cached.get("found") else None

        self.rate_limiter.wait(self.HOST_KEY, default_rate=5.0)
        try:
            resp = self._client.get(
                f"{self.BASE_URL}/search",
                params={"query": query, "format": "json", "size": 5},
            )
            resp.raise_for_status()
            results = resp.json().get("results") or []
        except (httpx.HTTPError, ValueError):
            return None

        if not results:
            if self.cache is not None:
                self.cache.set("uniprot_search", cache_params, {"found": False})
            return None

        # Prefer Swiss-Prot reviewed entry, then highest annotation score
        results.sort(
            key=lambda e: (
                1 if "Swiss-Prot" in str(e.get("entryType", "")) else 0,
                int(e.get("annotationScore", 0) or 0),
            ),
            reverse=True,
        )
        parsed = self._parse_entry(results[0])
        parsed["found"] = True
        if self.cache is not None:
            self.cache.set("uniprot_search", cache_params, parsed)
        return parsed

    @staticmethod
    def _parse_entry(entry: dict[str, Any]) -> dict[str, Any]:
        accession = entry.get("primaryAccession")
        entry_type = str(entry.get("entryType", ""))
        reviewed = "Swiss-Prot" in entry_type

        desc = entry.get("proteinDescription") or {}
        rec = desc.get("recommendedName") or desc.get("submissionNames", [{}])[0] or {}
        protein_name = (rec.get("fullName") or {}).get("value") or "Unknown protein"

        function_texts: list[str] = []
        for comment in entry.get("comments") or []:
            if comment.get("commentType") == "FUNCTION":
                for txt in comment.get("texts") or []:
                    val = txt.get("value")
                    if val:
                        function_texts.append(val)
        function_summary = " ".join(function_texts) if function_texts else None

        go_terms: list[str] = []
        interpro_domains: list[str] = []
        for xref in entry.get("uniProtKBCrossReferences") or []:
            db = xref.get("database")
            if db == "GO":
                props = {p.get("key"): p.get("value") for p in (xref.get("properties") or [])}
                term = props.get("GoTerm")
                if term and len(go_terms) < 10:
                    go_terms.append(f"{xref.get('id')}: {term}")
            elif db == "InterPro":
                props = {p.get("key"): p.get("value") for p in (xref.get("properties") or [])}
                name = props.get("EntryName") or xref.get("id")
                if name and len(interpro_domains) < 10:
                    interpro_domains.append(f"{xref.get('id')}: {name}")

        annotation_score = entry.get("annotationScore")
        if annotation_score is not None:
            annotation_score = max(1, min(5, int(round(float(annotation_score)))))

        name_lower = protein_name.lower()
        is_uncharacterized = (
            "uncharacterized" in name_lower
            or "putative" in name_lower
            or "hypothetical" in name_lower
            or function_summary is None
        )

        return {
            "uniprot_accession": accession,
            "uniprot_entry_name": entry.get("uniProtkbId"),
            "uniprot_reviewed": reviewed,
            "uniprot_annotation_score": annotation_score,
            "uniprot_protein_existence": entry.get("proteinExistence"),
            "uniprot_protein_name": protein_name,
            "uniprot_function_summary": function_summary,
            "is_uncharacterized": is_uncharacterized,
            "go_terms": go_terms,
            "interpro_domains": interpro_domains,
            "uniprot_url": f"https://www.uniprot.org/uniprotkb/{accession}" if accession else None,
            "alphafold_url": (
                f"https://alphafold.ebi.ac.uk/entry/{accession}" if accession else None
            ),
        }
