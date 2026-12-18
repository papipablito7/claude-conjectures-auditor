"""Step 2 — Verification orchestrator querying PubMed, Europe PMC, Crossref, UniProtKB, NCBI Gene, and ClinVar."""

from __future__ import annotations

import re
from datetime import UTC, datetime

from conjectures_auditor import __version__
from conjectures_auditor.clients import (
    CrossrefClient,
    EuropePmcClient,
    NcbiEntrezClient,
    UniProtClient,
)
from conjectures_auditor.models import (
    AuditDossier,
    CitationAuditRecord,
    CitationResolutionStatus,
    CitedReference,
    ClinicalVariantSummary,
    ConjectureInput,
    LiteratureHit,
    LiteratureSignal,
    ProteinGeneRecord,
    TargetEntity,
)
from conjectures_auditor.pipeline.scorer import score_audit_evidence
from conjectures_auditor.pipeline.wetlab_advisor import generate_wetlab_plan

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "in", "into", "is", "it", "its", "may", "of", "on", "or", "that", "the", "their",
    "this", "to", "via", "was", "were", "with", "using", "across", "during", "between",
    "shows", "show", "shown", "study", "studies", "paper", "report", "reported", "cells",
}

CONTRADICTION_MARKERS = (
    "refute",
    "refuted",
    "no evidence of",
    "fails to cleave",
    "does not cleave",
    "does not encode",
    "non-functional artifact",
    "sequencing artifact",
    "template switching artifact",
    "false positive",
    "contradicts",
    "disproves",
)


def _tokenize(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]{3,}", text.lower())
    return {t for t in tokens if t not in STOP_WORDS}


def _keyword_overlap(claimed: str, resolved_text: str) -> float:
    claim_tokens = _tokenize(claimed)
    if not claim_tokens:
        return 0.0
    resolved_tokens = _tokenize(resolved_text)
    if not resolved_tokens:
        return 0.0
    overlap = claim_tokens & resolved_tokens
    return round(min(1.0, len(overlap) / max(1, min(len(claim_tokens), 8))), 3)


class ConjectureVerifier:
    """Runs traceable, deterministic multi-database verification for a single conjecture."""

    def __init__(
        self,
        ncbi: NcbiEntrezClient,
        europe_pmc: EuropePmcClient,
        uniprot: UniProtClient,
        crossref: CrossrefClient,
    ) -> None:
        self.ncbi = ncbi
        self.europe_pmc = europe_pmc
        self.uniprot = uniprot
        self.crossref = crossref

    def audit(self, conjecture: ConjectureInput) -> AuditDossier:
        """Execute full literature, protein/gene, clinical, and scoring audit."""
        queries_executed: list[str] = []

        # 1. Batch-verify declared citations via Europe PMC first, with Crossref/PubMed fallback
        citations_checked = self._verify_all_citations(conjecture.cited_references, queries_executed)

        # 2. Independent literature prior-art & refutation search
        literature_hits = self._search_independent_literature(
            conjecture, citations_checked, queries_executed
        )

        # 3. Protein & gene verification (UniProtKB + NCBI Gene)
        protein_gene_records = [
            self._verify_target_entity(conjecture, target, queries_executed)
            for target in conjecture.targets
        ]

        # 4. Human clinical variant lookup (ClinVar)
        clinical_summary = self._verify_clinical_relevance(conjecture, queries_executed)

        # 5. Deterministic scoring + regulatory traffic light
        score = score_audit_evidence(
            conjecture=conjecture,
            citations=citations_checked,
            literature_hits=literature_hits,
            protein_records=protein_gene_records,
            clinical=clinical_summary,
        )

        # 6. Mechanism-tailored wet-lab validation plan
        wetlab_plan = generate_wetlab_plan(
            conjecture=conjecture,
            protein_records=protein_gene_records,
            clinical=clinical_summary,
            score=score,
        )

        return AuditDossier(
            conjecture=conjecture,
            conjecture_sha256=conjecture.content_sha256(),
            audited_at_utc=datetime.now(UTC),
            tool_version=__version__,
            queries_executed=queries_executed,
            citations_checked=citations_checked,
            literature_hits=literature_hits,
            protein_gene_records=protein_gene_records,
            clinical_summary=clinical_summary,
            score=score,
            wetlab_plan=wetlab_plan,
        )

    # ------------------------------------------------------------------
    # Citation Verification (Batched Europe PMC + Crossref/PubMed Fallback)
    # ------------------------------------------------------------------
    def _verify_all_citations(
        self, refs: list[CitedReference], queries_executed: list[str]
    ) -> list[CitationAuditRecord]:
        dois = [self.crossref.normalize_doi(r.doi) for r in refs if r.doi]
        pmcids = [r.pmcid.strip().upper() for r in refs if r.pmcid]
        pmids = [r.pmid.strip() for r in refs if r.pmid]

        epmc_batch: dict[str, dict] = {}
        if dois or pmcids or pmids:
            queries_executed.append(
                f"EuropePMC batch citation lookup: {len(dois)} DOIs, {len(pmcids)} PMCIDs, {len(pmids)} PMIDs"
            )
            epmc_batch = self.europe_pmc.batch_lookup(dois=dois, pmcids=pmcids, pmids=pmids)

        return [self._verify_citation(ref, epmc_batch, queries_executed) for ref in refs]

    def _verify_citation(
        self,
        ref: CitedReference,
        epmc_batch: dict[str, dict],
        queries_executed: list[str],
    ) -> CitationAuditRecord:
        if ref.pmid:
            clean_pmid = ref.pmid.strip()
            rec = epmc_batch.get(clean_pmid)
            if rec is None:
                queries_executed.append(f"NCBI PubMed efetch: PMID={clean_pmid}")
                rec = self.ncbi.fetch_pubmed_by_pmid(clean_pmid)
            return self._build_citation_record(ref, "pmid", clean_pmid, rec)

        if ref.doi:
            clean_doi = self.crossref.normalize_doi(ref.doi)
            epmc = epmc_batch.get(clean_doi.lower())
            if epmc is not None:
                return self._build_citation_record(ref, "doi", clean_doi, epmc)

            queries_executed.append(f"Crossref fallback lookup: DOI={clean_doi}")
            cr = self.crossref.lookup_doi(clean_doi)
            if cr.get("found"):
                return self._build_citation_record(ref, "doi", clean_doi, cr)
            return self._build_citation_record(ref, "doi", clean_doi, None)

        if ref.pmcid:
            clean_pmc = ref.pmcid.strip().upper()
            if not clean_pmc.startswith("PMC"):
                clean_pmc = f"PMC{clean_pmc}"
            epmc = epmc_batch.get(clean_pmc)
            if epmc is None:
                queries_executed.append(f"PubMed fallback lookup: PMCID={clean_pmc}")
                epmc = self.ncbi.fetch_pubmed_by_pmcid(clean_pmc)
            return self._build_citation_record(ref, "pmcid", clean_pmc, epmc)

        # Non-indexed reference (e.g., doctoral thesis PDF, Anthropic technical report)
        return CitationAuditRecord(
            raw_citation=ref.raw_citation,
            claimed_finding=ref.claimed_finding,
            identifier_type="url" if ref.url else "none",
            identifier_value=ref.url,
            status=CitationResolutionStatus.UNRESOLVABLE_EXTERNAL,
            resolved_url=ref.url,
            notes="No PMID/DOI/PMCID provided (e.g., thesis or technical report); manual verification required.",
        )

    @staticmethod
    def _build_citation_record(
        ref: CitedReference,
        id_type: str,
        id_value: str,
        resolved: dict | None,
    ) -> CitationAuditRecord:
        if resolved is None:
            return CitationAuditRecord(
                raw_citation=ref.raw_citation,
                claimed_finding=ref.claimed_finding,
                identifier_type=id_type,
                identifier_value=id_value,
                status=CitationResolutionStatus.NOT_FOUND,
                notes=f"Identifier {id_type.upper()}={id_value} did not resolve in official registries.",
            )

        is_retracted = bool(resolved.get("is_retracted"))
        title = resolved.get("title") or ""
        abstract = resolved.get("abstract") or ""
        overlap = _keyword_overlap(
            f"{ref.claimed_finding} {ref.raw_citation}",
            f"{title} {abstract}",
        )
        status = (
            CitationResolutionStatus.VERIFIED_RETRACTED
            if is_retracted
            else CitationResolutionStatus.VERIFIED
        )
        note = (
            "ALERT: Official registry flags this publication as RETRACTED."
            if is_retracted
            else (
                "Resolved in official registry; strong topical alignment."
                if overlap >= 0.35
                else "Resolved in official registry; low lexical overlap with claim summary (verify context)."
            )
        )
        return CitationAuditRecord(
            raw_citation=ref.raw_citation,
            claimed_finding=ref.claimed_finding,
            identifier_type=id_type,
            identifier_value=id_value,
            status=status,
            resolved_title=title or None,
            resolved_year=resolved.get("year"),
            resolved_journal=resolved.get("journal"),
            resolved_pmid=resolved.get("pmid"),
            resolved_doi=resolved.get("doi"),
            resolved_url=resolved.get("url"),
            is_retracted=is_retracted,
            keyword_overlap_score=overlap,
            notes=note,
        )

    # ------------------------------------------------------------------
    # Independent Literature Search (Prior Art & Refutation)
    # ------------------------------------------------------------------
    def _search_independent_literature(
        self,
        conjecture: ConjectureInput,
        checked_citations: list[CitationAuditRecord],
        queries_executed: list[str],
    ) -> list[LiteratureHit]:
        cited_dois = {
            c.resolved_doi.lower() for c in checked_citations if c.resolved_doi
        } | {
            self.crossref.normalize_doi(r.doi).lower()
            for r in conjecture.cited_references
            if r.doi
        }
        cited_pmids = {c.resolved_pmid for c in checked_citations if c.resolved_pmid} | {
            r.pmid for r in conjecture.cited_references if r.pmid
        }
        cited_pmcids = {
            r.pmcid.upper() for r in conjecture.cited_references if r.pmcid
        }

        primary = next((t for t in conjecture.targets if t.is_primary), conjecture.targets[0])
        entity_term = (
            primary.gene_symbol
            or (conjecture.search_keywords[0] if conjecture.search_keywords else None)
            or primary.protein_name
            or conjecture.title[:40]
        )
        # Keep search term clean (strip quotes/brackets)
        safe_entity = re.sub(r'["\[\]()]', "", str(entity_term)).strip()
        mech_terms = [
            re.sub(r'["\[\]()]', "", t).strip()
            for t in (conjecture.prior_art_query_terms or conjecture.search_keywords[:2])
            if t.strip()
        ]
        mech_clause = " OR ".join(f'"{t}"' for t in mech_terms[:3]) or f'"{safe_entity}"'

        pm_query_specific = f'("{safe_entity}"[Title/Abstract]) AND ({mech_clause})'
        epmc_query = f'("{safe_entity}") AND ({mech_clause})'

        queries_executed.append(f"PubMed search: {pm_query_specific}")
        pm_hits = self.ncbi.search_pubmed(pm_query_specific, retmax=5)

        queries_executed.append(f"EuropePMC search (incl. preprints): {epmc_query}")
        epmc_hits = self.europe_pmc.search(epmc_query, page_size=6)

        combined_raw: list[tuple[dict, str]] = [
            (h, pm_query_specific) for h in pm_hits
        ] + [
            (h, epmc_query) for h in epmc_hits
        ]

        seen_keys: set[str] = set()
        results: list[LiteratureHit] = []

        for raw, matched_q in combined_raw:
            pmid = raw.get("pmid")
            doi = (raw.get("doi") or "").lower() or None
            pmcid = (raw.get("pmcid") or "").upper() or None
            norm_title = re.sub(r"\W+", "", str(raw.get("title", "")).lower())

            # Skip papers already explicitly cited by Anthropic in the conjecture card
            if (pmid and pmid in cited_pmids) or (doi and doi in cited_dois) or (
                pmcid and pmcid in cited_pmcids
            ):
                continue

            dedup_key = pmid or doi or norm_title[:60]
            if not dedup_key or dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            signal, reason = self._classify_literature_signal(conjecture, entity_term, raw)
            results.append(
                LiteratureHit(
                    source=raw.get("source", "pubmed"),
                    title=raw.get("title", "Untitled"),
                    journal=raw.get("journal"),
                    year=raw.get("year"),
                    authors=raw.get("authors"),
                    pmid=pmid,
                    pmcid=pmcid,
                    doi=raw.get("doi"),
                    url=raw.get("url") or "",
                    is_preprint=bool(raw.get("is_preprint")),
                    is_retracted=bool(raw.get("is_retracted")),
                    cited_by_count=raw.get("cited_by_count"),
                    matched_query=matched_q,
                    signal=signal,
                    signal_reason=reason,
                )
            )

        # Rank contradictions and prior art first
        priority = {
            LiteratureSignal.POTENTIAL_CONTRADICTION: 0,
            LiteratureSignal.PRIOR_ART_OVERLAP: 1,
            LiteratureSignal.SUPPORTING_CONTEXT: 2,
            LiteratureSignal.BACKGROUND: 3,
        }
        results.sort(key=lambda h: (priority[h.signal], -(h.year or 0)))
        return results[:12]

    @staticmethod
    def _classify_literature_signal(
        conjecture: ConjectureInput, entity_term: str, raw: dict
    ) -> tuple[LiteratureSignal, str]:
        text = f"{raw.get('title', '')} {raw.get('abstract', '')}".lower()
        entity_present = entity_term.lower() in text

        prior_terms = [t.lower() for t in (conjecture.prior_art_query_terms or conjecture.search_keywords)]
        matched_prior = [t for t in prior_terms if t in text]

        contradiction_hits = [m for m in CONTRADICTION_MARKERS if m in text]
        if entity_present and matched_prior and contradiction_hits:
            return (
                LiteratureSignal.POTENTIAL_CONTRADICTION,
                f"Mentions '{entity_term}' + mechanism ({', '.join(matched_prior[:2])}) alongside refutation/artifact phrasing ('{contradiction_hits[0]}').",
            )

        if entity_present and len(matched_prior) >= 2:
            return (
                LiteratureSignal.PRIOR_ART_OVERLAP,
                f"Independent publication matching '{entity_term}' and multiple core conjecture terms ({', '.join(matched_prior[:3])}).",
            )

        if entity_present and len(matched_prior) == 1:
            return (
                LiteratureSignal.SUPPORTING_CONTEXT,
                f"Discusses '{entity_term}' in context of '{matched_prior[0]}' without matching full proposed mechanism.",
            )

        return (
            LiteratureSignal.BACKGROUND,
            "Related biological background retrieved by automated query.",
        )

    # ------------------------------------------------------------------
    # Protein & Gene Database Grounding
    # ------------------------------------------------------------------
    def _verify_target_entity(
        self,
        conjecture: ConjectureInput,
        target: TargetEntity,
        queries_executed: list[str],
    ) -> ProteinGeneRecord:
        label = target.gene_symbol or target.protein_name or target.uniprot_accession or "Unknown"

        # UniProtKB lookup (only when an explicit accession or plausible gene symbol is present)
        up_data: dict | None = None
        if target.uniprot_accession:
            queries_executed.append(f"UniProtKB accession lookup: {target.uniprot_accession}")
            up_data = self.uniprot.get_by_accession(target.uniprot_accession)
        if up_data is None and target.gene_symbol:
            queries_executed.append(
                f"UniProtKB search: gene={target.gene_symbol} org={conjecture.organism}"
            )
            up_data = self.uniprot.search_protein(
                gene_symbol=target.gene_symbol,
                taxonomy_id=conjecture.taxonomy_id,
                organism_name=(
                    conjecture.organism
                    if conjecture.taxonomy_id is None
                    and conjecture.organism != conjecture.organism_group
                    else None
                ),
            )

        # NCBI Gene lookup (only when gene ID or clean symbol is present)
        gene_data: dict | None = None
        if target.ncbi_gene_id or target.gene_symbol:
            org_filter = (
                conjecture.organism
                if conjecture.organism != conjecture.organism_group
                else None
            )
            queries_executed.append(
                f"NCBI Gene lookup: symbol={target.gene_symbol} id={target.ncbi_gene_id} org={org_filter or 'any'}"
            )
            gene_data = self.ncbi.lookup_gene(
                gene_symbol=target.gene_symbol,
                ncbi_gene_id=target.ncbi_gene_id,
                organism=org_filter,
            )

        found_up = up_data is not None
        found_gene = gene_data is not None

        is_uncharacterized = bool((up_data or {}).get("is_uncharacterized"))
        gene_type = (gene_data or {}).get("ncbi_gene_type") or ""
        if not found_up and found_gene and "ncrna" in gene_type.lower():
            is_uncharacterized = True

        alignment, notes = self._assess_database_alignment(up_data, gene_data, is_uncharacterized)

        return ProteinGeneRecord(
            queried_entity=label,
            organism_queried=conjecture.organism,
            found_in_uniprot=found_up,
            uniprot_accession=(up_data or {}).get("uniprot_accession"),
            uniprot_entry_name=(up_data or {}).get("uniprot_entry_name"),
            uniprot_reviewed=(up_data or {}).get("uniprot_reviewed"),
            uniprot_annotation_score=(up_data or {}).get("uniprot_annotation_score"),
            uniprot_protein_existence=(up_data or {}).get("uniprot_protein_existence"),
            uniprot_protein_name=(up_data or {}).get("uniprot_protein_name"),
            uniprot_function_summary=(up_data or {}).get("uniprot_function_summary"),
            is_uncharacterized=is_uncharacterized,
            go_terms=(up_data or {}).get("go_terms") or [],
            interpro_domains=(up_data or {}).get("interpro_domains") or [],
            uniprot_url=(up_data or {}).get("uniprot_url"),
            alphafold_url=(up_data or {}).get("alphafold_url"),
            found_in_ncbi_gene=found_gene,
            ncbi_gene_id=(gene_data or {}).get("ncbi_gene_id"),
            ncbi_official_symbol=(gene_data or {}).get("ncbi_official_symbol"),
            ncbi_description=(gene_data or {}).get("ncbi_description"),
            ncbi_gene_type=gene_type or None,
            ncbi_chromosome=(gene_data or {}).get("ncbi_chromosome"),
            ncbi_summary=(gene_data or {}).get("ncbi_summary"),
            ncbi_gene_url=(gene_data or {}).get("ncbi_gene_url"),
            alignment_assessment=alignment,
            notes=notes,
        )

    @staticmethod
    def _assess_database_alignment(
        up_data: dict | None,
        gene_data: dict | None,
        is_uncharacterized: bool,
    ) -> tuple[str, str]:
        if up_data is None and gene_data is None:
            return (
                "novel_or_unindexed",
                "Not indexed in UniProtKB or NCBI Gene (expected for newly identified phage/metagenomic families or unannotated ORFs; check GenBank/RefSeq directly).",
            )
        if is_uncharacterized:
            return (
                "uncharacterized_gap",
                "Official database entry exists but lacks settled functional annotation (or is annotated as non-coding/uncharacterized), supporting genuine novelty.",
            )
        func_text = ((up_data or {}).get("uniprot_function_summary") or "").lower()
        if "unknown" in func_text or "unclear" in func_text or (up_data or {}).get("uniprot_annotation_score", 5) <= 3:
            return (
                "partially_annotated",
                "Entry exists in official database with partial annotation or explicitly open biological function.",
            )
        return (
            "well_characterized",
            "Well-annotated Swiss-Prot / NCBI Gene entry; conjecture proposes a non-canonical or secondary mechanism beyond standard annotation.",
        )

    # ------------------------------------------------------------------
    # Clinical Relevance (Human Only)
    # ------------------------------------------------------------------
    def _verify_clinical_relevance(
        self, conjecture: ConjectureInput, queries_executed: list[str]
    ) -> ClinicalVariantSummary:
        if not conjecture.is_human:
            return ClinicalVariantSummary(
                applicable=False,
                notes=f"Not applicable — target organism is non-human ({conjecture.organism}). Clinical weight redistributed to database & literature dimensions.",
            )

        primary = next((t for t in conjecture.targets if t.is_primary), conjecture.targets[0])
        gene_symbol = primary.gene_symbol
        if not gene_symbol:
            return ClinicalVariantSummary(
                applicable=True,
                notes="Human conjecture without an official HGNC gene symbol; ClinVar lookup skipped.",
            )

        queries_executed.append(f"NCBI ClinVar search: {gene_symbol}[gene]")
        raw = self.ncbi.lookup_clinvar(gene_symbol)

        if raw["pathogenic_count"] + raw["likely_pathogenic_count"] > 0:
            note = (
                f"ClinVar lists {raw['pathogenic_count']} pathogenic and "
                f"{raw['likely_pathogenic_count']} likely pathogenic variants for {gene_symbol}, "
                "confirming established human clinical relevance."
            )
        elif raw["total_clinvar_records"] > 0:
            note = (
                f"ClinVar lists {raw['total_clinvar_records']} total submissions for {gene_symbol}, "
                "with no confirmed pathogenic variants yet."
            )
        else:
            note = (
                f"No ClinVar variant records found for {gene_symbol} — consistent with an unstudied "
                "or non-coding human locus lacking clinical characterization."
            )

        return ClinicalVariantSummary(
            applicable=True,
            gene_symbol=raw["gene_symbol"],
            total_clinvar_records=raw["total_clinvar_records"],
            pathogenic_count=raw["pathogenic_count"],
            likely_pathogenic_count=raw["likely_pathogenic_count"],
            vus_count=raw["vus_count"],
            associated_conditions=raw["associated_conditions"],
            sample_variant_ids=raw["sample_variant_ids"],
            clinvar_search_url=raw["clinvar_search_url"],
            notes=note,
        )
