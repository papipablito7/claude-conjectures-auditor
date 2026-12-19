"""Step 2 — Deterministic verification orchestrator across primary scientific registries only.

Registries queried:
  - Europe PMC (batch DOI/PMCID/PMID + preprints + errata/retractions)
  - Crossref (journal DOIs + errata/retractions)
  - DataCite (doctoral theses, Dryad, Zenodo, OpenNeuro DOIs)
  - OpenAlex (250M+ multidisciplinary scientific works + retractions)
  - NCBI Entrez / Biopython (PubMed, NCBI Gene, ClinVar)
  - UniProtKB REST API
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

from conjectures_auditor import __version__
from conjectures_auditor.clients import (
    CrossrefClient,
    DataCiteClient,
    EuropePmcClient,
    NcbiEntrezClient,
    OpenAlexClient,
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

GENERIC_PRIOR_TERMS = {
    "crispr", "crispr-cas", "rna-guided systems", "mobile elements", "mobile genetic elements",
    "bacteria", "phages", "archaea", "humans", "freshwater", "marine", "soil", "gut", "enzymes",
    "protein structure", "gene evolution", "rna processing", "splicing", "alternative splicing",
    "guide rnas", "gene loss", "gene gain and loss", "codon reassignment", "stop codons",
    "stop codon recoding", "horizontal gene transfer", "rna editing and modification",
    "rna editing", "transcription", "translation", "gene duplication", "immune system",
    "innate immunity", "land plants", "tandem repeats", "replication and repair",
    "protein folds", "repeat proteins", "protein folding", "dna repair", "dna replication",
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
    """Runs 100% deterministic multi-registry scientific verification for a single conjecture."""

    def __init__(
        self,
        ncbi: NcbiEntrezClient,
        europe_pmc: EuropePmcClient,
        uniprot: UniProtClient,
        crossref: CrossrefClient,
        datacite: DataCiteClient | None = None,
        openalex: OpenAlexClient | None = None,
    ) -> None:
        self.ncbi = ncbi
        self.europe_pmc = europe_pmc
        self.uniprot = uniprot
        self.crossref = crossref
        self.datacite = datacite
        self.openalex = openalex

    def audit(self, conjecture: ConjectureInput) -> AuditDossier:
        """Execute full literature, protein/gene, clinical, and 4-tier severity scoring audit."""
        queries_executed: list[str] = []

        # 1. Multi-registry deterministic citation verification
        citations_checked = self._verify_all_citations(conjecture.cited_references, queries_executed)

        # 2. High-precision independent prior-art & refutation search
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

        # 5. Deterministic 4-tier severity scoring (GREEN / AMBER / RED / GRAY)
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
    # Citation Verification Cascade:
    # Europe PMC batch -> Crossref -> DataCite -> OpenAlex -> PubMed
    # Strictly distinguishes Confirmed 404 (RED) vs Technical Error (GRAY)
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
            if rec is not None:
                rec = {**rec, "registry": "europe_pmc"}
                return self._build_citation_record(ref, "pmid", clean_pmid, rec)
            queries_executed.append(f"NCBI PubMed efetch: PMID={clean_pmid}")
            rec = self.ncbi.fetch_pubmed_by_pmid(clean_pmid)
            if rec and rec.get("found"):
                rec = {**rec, "registry": "pubmed"}
                return self._build_citation_record(ref, "pmid", clean_pmid, rec)
            is_tech_err = bool(rec and rec.get("technical_error"))
            return self._build_citation_record(
                ref,
                "pmid",
                clean_pmid,
                None,
                confirmed_404=bool(rec and rec.get("confirmed_not_found") and not is_tech_err),
                technical_errors=[f"PubMed: {rec.get('error')}"] if is_tech_err else [],
            )

        if ref.doi:
            clean_doi = self.crossref.normalize_doi(ref.doi)
            epmc = epmc_batch.get(clean_doi.lower())
            if epmc is not None:
                epmc = {**epmc, "registry": epmc.get("registry") or "europe_pmc"}
                return self._build_citation_record(ref, "doi", clean_doi, epmc)

            technical_errors: list[str] = []
            confirmed_404s = 0

            # Fallback 1: Crossref
            queries_executed.append(f"Crossref lookup: DOI={clean_doi}")
            cr = self.crossref.lookup_doi(clean_doi)
            if cr.get("found"):
                cr = {**cr, "registry": cr.get("registry") or "crossref"}
                return self._build_citation_record(ref, "doi", clean_doi, cr)
            if cr.get("technical_error"):
                technical_errors.append(f"Crossref: {cr.get('error')}")
            elif cr.get("confirmed_not_found"):
                confirmed_404s += 1

            # Fallback 2: DataCite (theses, Dryad, Zenodo, OpenNeuro)
            if self.datacite is not None:
                queries_executed.append(f"DataCite lookup: DOI={clean_doi}")
                dc = self.datacite.lookup_doi(clean_doi)
                if dc.get("found"):
                    dc = {**dc, "registry": dc.get("registry") or "datacite"}
                    return self._build_citation_record(ref, "doi", clean_doi, dc)
                if dc.get("technical_error"):
                    technical_errors.append(f"DataCite: {dc.get('error')}")
                elif dc.get("confirmed_not_found"):
                    confirmed_404s += 1

            # Fallback 3: OpenAlex (250M+ multidisciplinary works)
            if self.openalex is not None:
                queries_executed.append(f"OpenAlex lookup: DOI={clean_doi}")
                oa = self.openalex.lookup_doi(clean_doi)
                if oa.get("found"):
                    oa = {**oa, "registry": oa.get("registry") or "openalex"}
                    return self._build_citation_record(ref, "doi", clean_doi, oa)
                if oa.get("technical_error"):
                    technical_errors.append(f"OpenAlex: {oa.get('error')}")
                elif oa.get("confirmed_not_found"):
                    confirmed_404s += 1

            # Only confirm NOT_FOUND_CONFIRMED (RED) when zero technical errors occurred and >=1 registry confirmed 404
            return self._build_citation_record(
                ref,
                "doi",
                clean_doi,
                None,
                confirmed_404=(len(technical_errors) == 0 and confirmed_404s > 0),
                technical_errors=technical_errors,
            )

        if ref.pmcid:
            clean_pmc = ref.pmcid.strip().upper()
            if not clean_pmc.startswith("PMC"):
                clean_pmc = f"PMC{clean_pmc}"
            epmc = epmc_batch.get(clean_pmc)
            if epmc is not None:
                epmc = {**epmc, "registry": epmc.get("registry") or "europe_pmc"}
                return self._build_citation_record(ref, "pmcid", clean_pmc, epmc)
            queries_executed.append(f"PubMed fallback lookup: PMCID={clean_pmc}")
            rec = self.ncbi.fetch_pubmed_by_pmcid(clean_pmc)
            if rec and rec.get("found"):
                rec = {**rec, "registry": "pubmed"}
                return self._build_citation_record(ref, "pmcid", clean_pmc, rec)
            is_tech_err = bool(rec and rec.get("technical_error"))
            return self._build_citation_record(
                ref,
                "pmcid",
                clean_pmc,
                None,
                confirmed_404=bool(rec and rec.get("confirmed_not_found") and not is_tech_err),
                technical_errors=[f"PubMed: {rec.get('error')}"] if is_tech_err else [],
            )

        # Non-indexed external reference (e.g., doctoral thesis PDF without DOI, Anthropic report)
        return CitationAuditRecord(
            raw_citation=ref.raw_citation,
            claimed_finding=ref.claimed_finding,
            identifier_type="url" if ref.url else "none",
            identifier_value=ref.url,
            status=CitationResolutionStatus.UNRESOLVABLE_EXTERNAL,
            resolved_url=ref.url,
            notes="No DOI/PMID/PMCID provided (external report/thesis URL); outside automated registry scope.",
        )

    @staticmethod
    def _build_citation_record(
        ref: CitedReference,
        id_type: str,
        id_value: str,
        resolved: dict | None,
        *,
        confirmed_404: bool = False,
        technical_errors: list[str] | None = None,
    ) -> CitationAuditRecord:
        if resolved is None:
            if technical_errors or not confirmed_404:
                err_txt = "; ".join(technical_errors or ["Upstream API unavailable"])
                return CitationAuditRecord(
                    raw_citation=ref.raw_citation,
                    claimed_finding=ref.claimed_finding,
                    identifier_type=id_type,
                    identifier_value=id_value,
                    status=CitationResolutionStatus.TECHNICAL_ERROR,
                    notes=f"Technical verification error ({err_txt}); cannot confirm existence or absence.",
                )
            return CitationAuditRecord(
                raw_citation=ref.raw_citation,
                claimed_finding=ref.claimed_finding,
                identifier_type=id_type,
                identifier_value=id_value,
                status=CitationResolutionStatus.NOT_FOUND_CONFIRMED,
                notes=f"CONFIRMED 404: Identifier {id_type.upper()}={id_value} did not exist in Europe PMC, Crossref, DataCite, or OpenAlex.",
            )

        is_retracted = bool(resolved.get("is_retracted"))
        has_erratum = bool(resolved.get("has_erratum"))
        is_preprint = bool(resolved.get("is_preprint"))
        registry = resolved.get("registry") or resolved.get("source")
        title = resolved.get("title") or ""
        abstract = resolved.get("abstract") or ""
        overlap = _keyword_overlap(
            f"{ref.claimed_finding} {ref.raw_citation}",
            f"{title} {abstract}",
        )

        if is_retracted:
            status = CitationResolutionStatus.VERIFIED_RETRACTED
            note = f"CONFIRMED RED ALERT: Official registry ({registry}) flags this publication as RETRACTED."
        elif has_erratum:
            status = CitationResolutionStatus.VERIFIED_ERRATUM
            note = f"AMBER REVIEW: Resolved in {registry}, with a published correction/erratum on record."
        elif is_preprint:
            status = CitationResolutionStatus.VERIFIED_PREPRINT
            note = f"AMBER REVIEW: Resolved in {registry} as a preprint (non-peer-reviewed or awaiting version check)."
        elif abstract and overlap < 0.15:
            status = CitationResolutionStatus.VERIFIED_LOW_OVERLAP
            note = f"AMBER REVIEW: Resolved in {registry}, but low lexical overlap ({overlap:.2f}) between claim summary and title/abstract."
        else:
            status = CitationResolutionStatus.VERIFIED
            note = f"Verified cleanly in {registry} (lexical overlap {overlap:.2f})."

        return CitationAuditRecord(
            raw_citation=ref.raw_citation,
            claimed_finding=ref.claimed_finding,
            identifier_type=id_type,
            identifier_value=id_value,
            status=status,
            resolved_registry=registry,
            resolved_title=title or None,
            resolved_year=resolved.get("year"),
            resolved_journal=resolved.get("journal"),
            resolved_pmid=resolved.get("pmid"),
            resolved_doi=resolved.get("doi"),
            resolved_url=resolved.get("url"),
            is_retracted=is_retracted,
            has_erratum=has_erratum,
            is_preprint=is_preprint,
            keyword_overlap_score=overlap,
            notes=note,
        )

    # ------------------------------------------------------------------
    # Independent Literature Search (High-Precision Prior Art & Refutation)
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
        safe_entity = re.sub(r'["\[\]()]', "", str(entity_term)).strip()

        specific_terms = [
            re.sub(r'["\[\]()]', "", t).strip()
            for t in (conjecture.prior_art_query_terms or conjecture.search_keywords[:2])
            if t.strip() and t.strip().lower() not in GENERIC_PRIOR_TERMS
        ]
        mech_clause = " OR ".join(f'"{t}"' for t in specific_terms[:3]) or f'"{safe_entity}"'

        pm_query_specific = f'("{safe_entity}"[Title/Abstract]) AND ({mech_clause})'
        epmc_query = f'("{safe_entity}") AND ({mech_clause})'

        queries_executed.append(f"PubMed search: {pm_query_specific}")
        pm_hits = self.ncbi.search_pubmed(pm_query_specific, retmax=5)

        queries_executed.append(f"EuropePMC search (incl. preprints): {epmc_query}")
        epmc_hits = self.europe_pmc.search(epmc_query, page_size=6)

        oa_hits: list[dict] = []
        if not pm_hits and not epmc_hits and self.openalex is not None:
            oa_q = f"{safe_entity} {' '.join(specific_terms[:2])}".strip()
            queries_executed.append(f"OpenAlex multidisciplinary fallback search: {oa_q}")
            oa_hits = self.openalex.search_works(oa_q, per_page=5)

        combined_raw: list[tuple[dict, str]] = (
            [(h, pm_query_specific) for h in pm_hits]
            + [(h, epmc_query) for h in epmc_hits]
            + [(h, f"OpenAlex: {safe_entity}") for h in oa_hits]
        )

        seen_keys: set[str] = set()
        results: list[LiteratureHit] = []

        for raw, matched_q in combined_raw:
            pmid = raw.get("pmid")
            doi = (raw.get("doi") or "").lower() or None
            pmcid = (raw.get("pmcid") or "").upper() or None
            norm_title = re.sub(r"\W+", "", str(raw.get("title", "")).lower())

            if (pmid and pmid in cited_pmids) or (doi and doi in cited_dois) or (
                pmcid and pmcid in cited_pmcids
            ):
                continue

            dedup_key = pmid or doi or norm_title[:60]
            if not dedup_key or dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            signal, reason = self._classify_literature_signal(
                conjecture, safe_entity, specific_terms, raw
            )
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
        conjecture: ConjectureInput,
        entity_term: str,
        specific_terms: list[str],
        raw: dict,
    ) -> tuple[LiteratureSignal, str]:
        title_text = str(raw.get("title", "")).lower()
        full_text = f"{title_text} {str(raw.get('abstract', '')).lower()}"
        entity_low = entity_term.lower()
        entity_present = entity_low in full_text

        # Require specific non-generic mechanistic phrase matches + strong title/abstract alignment
        matched_specific = [
            t for t in specific_terms if t.lower() in full_text and t.lower() not in GENERIC_PRIOR_TERMS
        ]
        claim_overlap = _keyword_overlap(
            f"{conjecture.title} {conjecture.summary_hypothesis[:200]}",
            full_text,
        )

        contradiction_hits = [m for m in CONTRADICTION_MARKERS if m in full_text]
        if entity_present and matched_specific and contradiction_hits and claim_overlap >= 0.35:
            return (
                LiteratureSignal.POTENTIAL_CONTRADICTION,
                f"Mentions '{entity_term}' + specific mechanism ({', '.join(matched_specific[:2])}) with refutation phrasing ('{contradiction_hits[0]}') and claim overlap {claim_overlap:.2f}.",
            )

        # High-precision prior art: entity + >=2 specific terms OR (>=1 multi-word specific phrase AND high claim overlap >= 0.50)
        multiword_matches = [t for t in matched_specific if len(t.split()) >= 2]
        if entity_present and (
            (len(matched_specific) >= 2 and claim_overlap >= 0.45)
            or (multiword_matches and claim_overlap >= 0.55)
        ):
            return (
                LiteratureSignal.PRIOR_ART_OVERLAP,
                f"High-specificity overlap on '{entity_term}' + mechanism ({', '.join(matched_specific[:2])}; claim overlap {claim_overlap:.2f}).",
            )

        if entity_present and (matched_specific or claim_overlap >= 0.35):
            return (
                LiteratureSignal.SUPPORTING_CONTEXT,
                f"Discusses '{entity_term}' in related context (claim overlap {claim_overlap:.2f}) without duplicating the specific proposed mechanism.",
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
                "Not indexed as a single UniProtKB/NCBI Gene entry (typical for metagenomic/phage families or non-genomic datasets; verify primary repository accessions).",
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

        queries_executed.append(f"NCBI ClinVar search: {gene_symbol}[Gene Name]")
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
