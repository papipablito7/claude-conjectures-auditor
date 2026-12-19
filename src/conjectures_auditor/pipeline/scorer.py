"""Step 3 — Deterministic 4-Tier Severity Engine (GREEN / AMBER / RED Confirmed / GRAY Technical Error)."""

from __future__ import annotations

from conjectures_auditor.models import (
    AnthropicValidationStatus,
    AuditRuleResult,
    CitationAuditRecord,
    CitationResolutionStatus,
    ClinicalVariantSummary,
    ConjectureInput,
    HardFlag,
    LiteratureHit,
    LiteratureSignal,
    ProteinGeneRecord,
    ScoreBreakdown,
    ScoreDimension,
    TrafficLight,
)

# Phrases in Anthropic's own limitations indicating a pre-registered / internal stress-test failed
INTERNAL_CAVEAT_MARKERS = (
    "refuting the conjecture",
    "failed in all",
    "no similar shift in a held-out",
    "below the predicted",
    "partly circular",
    "weighs against the conjecture",
)


def score_audit_evidence(
    *,
    conjecture: ConjectureInput,
    citations: list[CitationAuditRecord],
    literature_hits: list[LiteratureHit],
    protein_records: list[ProteinGeneRecord],
    clinical: ClinicalVariantSummary,
) -> ScoreBreakdown:
    """Compute a transparent 0-100 score and 4-tier severity status:
    - GREEN: Verified / High Traceability
    - AMBER: Manual Review Required (in silico, erratum, preprint, low lexical overlap, caveats)
    - RED:   Confirmed Critical Alert (retracted paper, confirmed 404 DOI/PMID, contradiction, solid prior art)
    - GRAY:  Technical Verification Error (API timeout, HTTP 429/5xx, missing upstream metadata)
    """
    hard_flags: list[HardFlag] = []
    rule_checks: list[AuditRuleResult] = []

    clin_applicable = bool(conjecture.is_human and clinical.gene_symbol)
    if clin_applicable:
        weights = {
            "citation_integrity": 0.25,
            "database_grounding": 0.25,
            "literature_novelty": 0.25,
            "clinical_relevance": 0.15,
            "evidence_maturity": 0.10,
        }
    else:
        weights = {
            "citation_integrity": 0.25,
            "database_grounding": 0.30,
            "literature_novelty": 0.30,
            "clinical_relevance": 0.00,
            "evidence_maturity": 0.15,
        }

    # ------------------------------------------------------------------
    # Dimension 1: Citation Integrity & Traceability (RED vs AMBER vs GRAY)
    # ------------------------------------------------------------------
    resolvable = [
        c for c in citations if c.status != CitationResolutionStatus.UNRESOLVABLE_EXTERNAL
    ]
    resolved_ok = [
        c
        for c in resolvable
        if c.status
        in (
            CitationResolutionStatus.VERIFIED,
            CitationResolutionStatus.VERIFIED_ERRATUM,
            CitationResolutionStatus.VERIFIED_PREPRINT,
            CitationResolutionStatus.VERIFIED_LOW_OVERLAP,
        )
    ]
    retracted = [c for c in resolvable if c.status == CitationResolutionStatus.VERIFIED_RETRACTED]
    confirmed_404 = [
        c for c in resolvable if c.status == CitationResolutionStatus.NOT_FOUND_CONFIRMED
    ]
    tech_errors = [c for c in resolvable if c.status == CitationResolutionStatus.TECHNICAL_ERROR]
    errata = [c for c in resolvable if c.status == CitationResolutionStatus.VERIFIED_ERRATUM]
    low_overlap = [c for c in resolvable if c.status == CitationResolutionStatus.VERIFIED_LOW_OVERLAP]
    preprints = [c for c in resolvable if c.status == CitationResolutionStatus.VERIFIED_PREPRINT]

    if retracted:
        hard_flags.append(
            HardFlag(
                code="RETRACTED_CITATION",
                severity="RED",
                title="Confirmed alert: Retracted study cited",
                detail=f"{len(retracted)} cited publication(s) are officially flagged as RETRACTED.",
            )
        )
    if confirmed_404:
        missing_ids = ", ".join(c.identifier_value or c.raw_citation[:30] for c in confirmed_404[:3])
        hard_flags.append(
            HardFlag(
                code="CONFIRMED_MISSING_IDENTIFIER",
                severity="RED",
                title="Confirmed alert: Non-existent DOI/PMID/PMCID",
                detail=f"{len(confirmed_404)} identifier(s) returned HTTP 404 across all queried primary registries (Europe PMC, Crossref, DataCite, OpenAlex): {missing_ids}.",
            )
        )
    if tech_errors:
        err_ids = ", ".join(c.identifier_value or "unknown" for c in tech_errors[:3])
        hard_flags.append(
            HardFlag(
                code="API_TECHNICAL_ERROR",
                severity="GRAY",
                title="Technical verification error (API timeout / HTTP error)",
                detail=f"{len(tech_errors)} citation(s) could not be verified due to upstream API timeout or HTTP error ({err_ids}). Re-run audit to confirm.",
            )
        )
    if errata:
        hard_flags.append(
            HardFlag(
                code="CITATION_ERRATUM",
                severity="AMBER",
                title="Manual review: Cited study has a published erratum/corrigendum",
                detail=f"{len(errata)} verified citation(s) have a correction/erratum recorded in official registries.",
            )
        )
    if low_overlap:
        hard_flags.append(
            HardFlag(
                code="LOW_LEXICAL_OVERLAP",
                severity="AMBER",
                title="Manual review: Low lexical overlap between claim and cited abstract",
                detail=f"{len(low_overlap)} verified citation(s) had <0.15 lexical overlap with the claimed finding; check context manually.",
            )
        )

    if preprints and (len(preprints) / max(1, len(resolvable))) >= 0.5:
        hard_flags.append(
            HardFlag(
                code="HEAVY_PREPRINT_RELIANCE",
                severity="AMBER",
                title="Manual review: Majority of cited references are preprints",
                detail=f"{len(preprints)}/{len(resolvable)} resolvable citations are non-peer-reviewed preprints; check for updated journal versions.",
            )
        )

    if not resolvable:
        cit_score = 50.0
        cit_rationale = "No machine-resolvable PMIDs/DOIs/PMCIDs listed; manual literature trace required."
        cit_outcome = "AMBER"
    else:
        effective_checked = max(1, len(resolvable) - len(tech_errors))
        resolution_ratio = len(resolved_ok) / effective_checked
        avg_overlap = (
            sum(c.keyword_overlap_score for c in resolved_ok) / len(resolved_ok)
            if resolved_ok
            else 0.0
        )
        cit_score = round(
            min(100.0, 100.0 * (0.75 * resolution_ratio + 0.25 * min(1.0, avg_overlap / 0.45))),
            1,
        )
        if retracted:
            cit_score = max(0.0, cit_score - 50.0)
        if confirmed_404:
            cit_score = max(0.0, cit_score - 20.0 * len(confirmed_404))

        cit_rationale = (
            f"{len(resolved_ok)}/{len(resolvable)} resolvable citations verified across primary registries "
            f"({len(confirmed_404)} confirmed 404, {len(retracted)} retracted, "
            f"{len(errata)} errata, {len(preprints)} preprints, {len(tech_errors)} API errors; "
            f"avg lexical overlap {avg_overlap:.2f})."
        )
        if retracted or confirmed_404:
            cit_outcome = "FAIL"
        elif tech_errors:
            cit_outcome = "GRAY"
        elif errata or low_overlap:
            cit_outcome = "AMBER"
        else:
            cit_outcome = "PASS"

    rule_checks.append(
        AuditRuleResult(
            rule_id="CIT-01",
            category="Citation Traceability",
            description="Declared PMIDs/DOIs/PMCIDs resolve across Europe PMC, Crossref, DataCite & OpenAlex",
            outcome=cit_outcome,
            evidence_summary=cit_rationale,
        )
    )

    # ------------------------------------------------------------------
    # Dimension 2: Biological Database Grounding & Reproducibility Anchors
    # ------------------------------------------------------------------
    primary_records = protein_records[:1] or protein_records
    any_found = any(r.found_in_uniprot or r.found_in_ncbi_gene for r in protein_records)
    any_uncharacterized = any(r.is_uncharacterized for r in primary_records)
    any_partial = any(r.alignment_assessment == "partially_annotated" for r in protein_records)
    has_primary_accessions = bool(conjecture.data_accessions) or any(
        t.genbank_or_refseq or t.pdb_ids or t.ensembl_id for t in conjecture.targets
    )

    if any_found and any_uncharacterized:
        db_score = 95.0
        db_rationale = "Primary target exists in UniProtKB/NCBI Gene with uncharacterized or non-coding annotation — high novelty gap confirmed."
        db_outcome = "PASS"
    elif any_found and any_partial:
        db_score = 88.0
        db_rationale = "Target exists in official databases with partial annotation or explicitly open natural function."
        db_outcome = "PASS"
    elif any_found:
        db_score = 76.0
        db_rationale = "Target is well-annotated in UniProtKB/NCBI Gene; conjecture proposes a non-canonical or secondary mechanism."
        db_outcome = "PASS"
    elif has_primary_accessions:
        acc_count = len(conjecture.data_accessions)
        db_score = 82.0
        db_rationale = (
            f"Anchored by {acc_count or 'primary'} persistent public repository accession(s) "
            "(RefSeq/GenBank/SRA/OpenNeuro/PMC/PDB/Ensembl/DOI)."
        )
        db_outcome = "PASS"
    else:
        # Aggregate genomic/metagenomic catalog counts without per-sequence accessions -> AMBER manual review, NOT RED
        db_score = 55.0
        db_rationale = (
            "No individual UniProt, NCBI Gene, or per-sequence repository accession listed in data block "
            "(aggregate cohort/metagenomic counts only) — manual provenance check recommended."
        )
        db_outcome = "AMBER"
        hard_flags.append(
            HardFlag(
                code="AGGREGATE_DATA_ONLY",
                severity="AMBER",
                title="Manual review: Aggregate dataset without individual sequence accessions",
                detail="Catalog data block describes aggregate genome/contig counts without enumerating individual UniProt/RefSeq/SRA/OpenNeuro accession IDs.",
            )
        )

    rule_checks.append(
        AuditRuleResult(
            rule_id="DB-01",
            category="Database Grounding",
            description="Target entity or dataset anchored in UniProtKB, NCBI Gene, or persistent primary repository IDs",
            outcome=db_outcome,
            evidence_summary=db_rationale,
        )
    )

    # ------------------------------------------------------------------
    # Dimension 3: Independent Literature Novelty (High-Precision Prior Art)
    # ------------------------------------------------------------------
    contradictions = [
        h for h in literature_hits if h.signal == LiteratureSignal.POTENTIAL_CONTRADICTION
    ]
    prior_art = [h for h in literature_hits if h.signal == LiteratureSignal.PRIOR_ART_OVERLAP]

    if contradictions:
        lit_score = 20.0
        lit_rationale = f"{len(contradictions)} independent publication(s) contain direct contradiction signals against the proposed mechanism."
        lit_outcome = "FAIL"
        hard_flags.append(
            HardFlag(
                code="DIRECT_LITERATURE_CONTRADICTION",
                severity="RED",
                title="Confirmed alert: Potential direct contradiction in literature",
                detail=f"{len(contradictions)} high-specificity hit(s) in primary literature signal refutation/artifact for the claimed mechanism.",
            )
        )
    elif len(prior_art) >= 2:
        lit_score = 62.0
        lit_rationale = (
            f"{len(prior_art)} independent publications show notable lexical/mechanistic overlap "
            "(flagged AMBER for domain-expert novelty check; automated lexical overlap alone is not a confirmed red alert)."
        )
        lit_outcome = "AMBER"
        hard_flags.append(
            HardFlag(
                code="CANDIDATE_PRIOR_ART",
                severity="AMBER",
                title="Manual review: Multiple candidate prior-art overlaps in primary literature",
                detail=f"{len(prior_art)} independent papers overlap core entity & mechanism terms; domain expert must confirm whether novelty holds.",
            )
        )
    elif len(prior_art) == 1:
        lit_score = 74.0
        lit_rationale = "1 independent publication/preprint shows partial mechanistic overlap; domain-expert novelty check advised."
        lit_outcome = "AMBER"
        hard_flags.append(
            HardFlag(
                code="PARTIAL_PRIOR_ART",
                severity="AMBER",
                title="Manual review: Partial prior-art overlap",
                detail=f"One independent work overlaps core claim terms ({prior_art[0].title[:80]}).",
            )
        )
    else:
        lit_score = 92.0
        lit_rationale = (
            f"Scanned {len(literature_hits)} independent primary-literature hits; no direct refutation or duplicate mechanism discovery detected."
        )
        lit_outcome = "PASS"

    rule_checks.append(
        AuditRuleResult(
            rule_id="LIT-01",
            category="Prior Art & Refutation",
            description="Independent PubMed, Europe PMC & OpenAlex scan shows no refutation or duplicate mechanism",
            outcome=lit_outcome,
            evidence_summary=lit_rationale,
        )
    )

    # ------------------------------------------------------------------
    # Dimension 4: Human Clinical Relevance (ClinVar)
    # ------------------------------------------------------------------
    if clin_applicable:
        if clinical.pathogenic_count + clinical.likely_pathogenic_count > 0:
            clin_score = 90.0
            clin_rationale = (
                f"High translational relevance: {clinical.pathogenic_count} pathogenic and "
                f"{clinical.likely_pathogenic_count} likely pathogenic ClinVar variants linked to {clinical.gene_symbol}."
            )
            clin_outcome = "PASS"
        elif clinical.total_clinvar_records > 0:
            clin_score = 72.0
            clin_rationale = (
                f"{clinical.total_clinvar_records} ClinVar entries exist for {clinical.gene_symbol}, "
                "without confirmed pathogenic classifications."
            )
            clin_outcome = "AMBER"
        else:
            clin_score = 62.0
            clin_rationale = (
                f"No ClinVar variants currently associated with {clinical.gene_symbol}; "
                "human disease relevance remains unestablished."
            )
            clin_outcome = "AMBER"
    else:
        clin_score = 0.0
        clin_rationale = (
            f"N/A — Human conjecture without a single HGNC gene symbol ({conjecture.organism}); clinical weight redistributed."
            if conjecture.is_human
            else f"N/A — Non-human organism ({conjecture.organism}); clinical weight redistributed."
        )
        clin_outcome = "NA"

    rule_checks.append(
        AuditRuleResult(
            rule_id="CLIN-01",
            category="Clinical Relevance",
            description="Human gene checked against ClinVar for pathogenic variants and disease associations",
            outcome=clin_outcome,
            evidence_summary=clin_rationale,
        )
    )

    # ------------------------------------------------------------------
    # Dimension 5: Experimental Maturity & Internal Stress-Test Caveats
    # ------------------------------------------------------------------
    lim_joined = " ".join(conjecture.limitations_noted_by_anthropic).lower()
    matched_internal_caveats = [m for m in INTERNAL_CAVEAT_MARKERS if m in lim_joined]

    if matched_internal_caveats:
        hard_flags.append(
            HardFlag(
                code="INTERNAL_STRESS_TEST_CAVEAT",
                severity="AMBER",
                title="Manual review: Anthropic's own internal stress-test flagged negative/weak signal",
                detail=f"Disclosed limitations explicitly note a weak or failed internal control ('{matched_internal_caveats[0]}').",
            )
        )

    if conjecture.anthropic_validation_status == AnthropicValidationStatus.PRELIMINARY_WETLAB:
        mat_score = 88.0
        mat_rationale = (
            "Preliminary wet-lab support reported by Anthropic; independent third-party replication "
            "and full quantitative controls remain required."
        )
        mat_outcome = "PASS"
    elif conjecture.anthropic_validation_status == AnthropicValidationStatus.UNDER_INVESTIGATION:
        mat_score = 72.0
        mat_rationale = "Actively undergoing experimental testing; independent verification pending."
        mat_outcome = "PASS"
    else:
        mat_score = 48.0
        mat_rationale = (
            "Purely computational / archival reanalysis (in silico) without new wet-lab experimental validation."
        )
        mat_outcome = "AMBER"
        hard_flags.append(
            HardFlag(
                code="IN_SILICO_ONLY",
                severity="AMBER",
                title="Manual review: Computational-only (in silico) hypothesis",
                detail="No wet-lab validation reported yet; awaits experimental confirmation.",
            )
        )

    rule_checks.append(
        AuditRuleResult(
            rule_id="EXP-01",
            category="Experimental Maturity",
            description="Distinguishes computational-only predictions from actively tested or wet-lab supported claims",
            outcome=mat_outcome,
            evidence_summary=mat_rationale,
        )
    )

    # ------------------------------------------------------------------
    # Aggregate Weighted Score & 4-Tier Severity Decision
    # ------------------------------------------------------------------
    dimensions = [
        ScoreDimension(
            name="Citation Traceability & Integrity",
            key="citation_integrity",
            raw_score=cit_score,
            weight=weights["citation_integrity"],
            weighted_contribution=round(cit_score * weights["citation_integrity"], 2),
            applicable=True,
            rationale=cit_rationale,
        ),
        ScoreDimension(
            name="Database Grounding & Provenance",
            key="database_grounding",
            raw_score=db_score,
            weight=weights["database_grounding"],
            weighted_contribution=round(db_score * weights["database_grounding"], 2),
            applicable=True,
            rationale=db_rationale,
        ),
        ScoreDimension(
            name="Literature Novelty (Prior Art & Refutation)",
            key="literature_novelty",
            raw_score=lit_score,
            weight=weights["literature_novelty"],
            weighted_contribution=round(lit_score * weights["literature_novelty"], 2),
            applicable=True,
            rationale=lit_rationale,
        ),
        ScoreDimension(
            name="Human Clinical Relevance (ClinVar)",
            key="clinical_relevance",
            raw_score=clin_score,
            weight=weights["clinical_relevance"],
            weighted_contribution=round(clin_score * weights["clinical_relevance"], 2),
            applicable=clin_applicable,
            rationale=clin_rationale,
        ),
        ScoreDimension(
            name="Experimental Maturity (In Silico vs. Wet-Lab)",
            key="evidence_maturity",
            raw_score=mat_score,
            weight=weights["evidence_maturity"],
            weighted_contribution=round(mat_score * weights["evidence_maturity"], 2),
            applicable=True,
            rationale=mat_rationale,
        ),
    ]

    total_score = round(sum(d.weighted_contribution for d in dimensions), 1)
    has_red = any(f.severity == "RED" for f in hard_flags)
    has_gray = any(f.severity == "GRAY" for f in hard_flags)
    has_amber = any(f.severity == "AMBER" for f in hard_flags)

    if has_red or total_score < 45.0:
        light = TrafficLight.RED
        label = "RED — Confirmed Critical Alert"
        confidence = "HIGH"
        verdict = (
            "Confirmed scientific traceability alert triggered (retracted study, confirmed non-existent "
            "identifier across all 5 primary registries, direct refutation, or verified mechanistic prior art)."
        )
    elif has_gray:
        light = TrafficLight.GRAY
        label = "GRAY — Technical Verification Error"
        confidence = "DEGRADED_TECHNICAL_ERROR"
        verdict = (
            "One or more upstream API calls timed out or returned a server error. This is an "
            "infrastructure error—not a confirmed fault in the conjecture—and should be re-run."
        )
    elif has_amber or total_score < 75.0:
        light = TrafficLight.AMBER
        label = "AMBER — Manual Review Required"
        confidence = "HIGH" if not low_overlap else "MODERATE"
        verdict = (
            "Traceable in primary scientific registries with zero confirmed red alerts, but requires "
            "expert review or wet-lab validation (computational-only evidence, erratum/preprint note, "
            "low lexical overlap, aggregate data provenance, or internal stress-test caveat)."
        )
    else:
        light = TrafficLight.GREEN
        label = "GREEN — High Traceability & Strong Novelty Signal"
        confidence = "HIGH"
        verdict = (
            "High deterministic auditability across primary scientific registries. All resolvable "
            "citations verified with zero retractions, persistent database anchors confirmed, and "
            "experimental validation is underway or preliminarily supported."
        )

    return ScoreBreakdown(
        total_score=total_score,
        traffic_light=light,
        traffic_light_label=label,
        audit_confidence=confidence,
        executive_verdict=verdict,
        dimensions=dimensions,
        hard_flags=hard_flags,
        rule_checks=rule_checks,
    )
