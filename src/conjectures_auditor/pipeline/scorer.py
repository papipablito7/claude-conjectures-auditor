"""Step 3 — Deterministic Evidence & Traceability Index (0-100) and Regulatory Traffic Light."""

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


def score_audit_evidence(
    *,
    conjecture: ConjectureInput,
    citations: list[CitationAuditRecord],
    literature_hits: list[LiteratureHit],
    protein_records: list[ProteinGeneRecord],
    clinical: ClinicalVariantSummary,
) -> ScoreBreakdown:
    """Compute a transparent, reproducible 0-100 score and GREEN/YELLOW/RED traffic light."""
    hard_flags: list[HardFlag] = []
    rule_checks: list[AuditRuleResult] = []

    # Adaptive weights: redistribute clinical weight cleanly for non-human organisms
    if conjecture.is_human:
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
    # Dimension 1: Citation Integrity & Traceability
    # ------------------------------------------------------------------
    resolvable = [
        c for c in citations if c.status != CitationResolutionStatus.UNRESOLVABLE_EXTERNAL
    ]
    verified = [c for c in resolvable if c.status == CitationResolutionStatus.VERIFIED]
    retracted = [c for c in resolvable if c.status == CitationResolutionStatus.VERIFIED_RETRACTED]
    not_found = [c for c in resolvable if c.status == CitationResolutionStatus.NOT_FOUND]

    if retracted:
        hard_flags.append(
            HardFlag(
                code="RETRACTED_CITATION",
                severity="RED",
                title="Retracted literature cited",
                detail=f"{len(retracted)} cited reference(s) are flagged as RETRACTED in official registries.",
            )
        )
    if not_found:
        # Distinguish a single very-recent preprint DOI edge case vs clear hallucinated identifiers
        missing_ids = ", ".join(c.identifier_value or c.raw_citation[:30] for c in not_found[:3])
        if len(not_found) >= 2 or len(verified) == 0:
            hard_flags.append(
                HardFlag(
                    code="HALLUCINATED_CITATION",
                    severity="RED",
                    title="Unresolved / potentially fabricated citations",
                    detail=f"{len(not_found)} citation identifier(s) failed to resolve in PubMed/Crossref/Europe PMC: {missing_ids}.",
                )
            )
        else:
            hard_flags.append(
                HardFlag(
                    code="SINGLE_UNRESOLVED_CITATION",
                    severity="YELLOW",
                    title="Single citation identifier unresolved",
                    detail=f"1 citation identifier ({missing_ids}) did not resolve via automated APIs (may be a brand-new preprint or typo); manual audit advised.",
                )
            )

    if not resolvable:
        cit_score = 50.0
        cit_rationale = "No machine-resolvable PMIDs/DOIs/PMCIDs listed; manual literature trace required."
        rule_checks.append(
            AuditRuleResult(
                rule_id="CIT-01",
                category="Citation Traceability",
                description="Declared PMIDs/DOIs/PMCIDs resolve in official registries",
                outcome="WARN",
                evidence_summary=cit_rationale,
            )
        )
    else:
        resolution_ratio = len(verified) / len(resolvable)
        avg_overlap = (
            sum(c.keyword_overlap_score for c in verified) / len(verified) if verified else 0.0
        )
        # 75% weight on existence/non-retraction, 25% weight on lexical alignment with claim
        cit_score = round(100.0 * (0.75 * resolution_ratio + 0.25 * min(1.0, avg_overlap / 0.45)), 1)
        if retracted:
            cit_score = max(0.0, cit_score - 50.0)
        cit_rationale = (
            f"{len(verified)}/{len(resolvable)} resolvable citations verified "
            f"({len(not_found)} unresolved, {len(retracted)} retracted; avg lexical alignment {avg_overlap:.2f})."
        )
        rule_checks.append(
            AuditRuleResult(
                rule_id="CIT-01",
                category="Citation Traceability",
                description="Declared PMIDs/DOIs/PMCIDs resolve in official registries without retractions",
                outcome="FAIL" if (retracted or len(not_found) >= 2) else ("WARN" if not_found else "PASS"),
                evidence_summary=cit_rationale,
            )
        )

    # ------------------------------------------------------------------
    # Dimension 2: Biological Database Grounding & Annotation Gap
    # ------------------------------------------------------------------
    primary_records = protein_records[:1] or protein_records
    any_found = any(r.found_in_uniprot or r.found_in_ncbi_gene for r in protein_records)
    any_uncharacterized = any(r.is_uncharacterized for r in primary_records)
    any_partial = any(r.alignment_assessment == "partially_annotated" for r in protein_records)
    has_genbank_or_pdb = bool(conjecture.data_accessions) or any(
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
        db_score = 72.0
        db_rationale = "Target is already well-annotated in UniProtKB/NCBI Gene; proposed mechanism must be verified as a genuine novel secondary function."
        db_outcome = "WARN"
    elif has_genbank_or_pdb:
        acc_count = len(conjecture.data_accessions)
        db_score = 80.0
        db_rationale = (
            f"Not curated as a single Swiss-Prot entry; anchored by {acc_count or 'primary'} public repository "
            "accession(s) (GenBank/RefSeq/SRA/BioProject/PDB/Ensembl) consistent with novel metagenomic or genomic discoveries."
        )
        db_outcome = "PASS"
    else:
        db_score = 25.0
        db_rationale = "Target gene/protein could not be grounded in UniProtKB, NCBI Gene, or public repository accessions."
        db_outcome = "FAIL"
        hard_flags.append(
            HardFlag(
                code="UNGROUNDED_ENTITY",
                severity="RED",
                title="Target gene/protein not grounded in official databases",
                detail="Neither UniProtKB nor NCBI Gene returned a record and no primary sequence/archive accession was provided.",
            )
        )

    rule_checks.append(
        AuditRuleResult(
            rule_id="DB-01",
            category="Database Grounding",
            description="Target gene/protein verified in UniProtKB / NCBI Gene with documented annotation status",
            outcome=db_outcome,
            evidence_summary=db_rationale,
        )
    )

    # ------------------------------------------------------------------
    # Dimension 3: Independent Literature Novelty vs. Prior Art / Refutation
    # ------------------------------------------------------------------
    contradictions = [
        h for h in literature_hits if h.signal == LiteratureSignal.POTENTIAL_CONTRADICTION
    ]
    prior_art = [h for h in literature_hits if h.signal == LiteratureSignal.PRIOR_ART_OVERLAP]
    preprint_prior = [h for h in prior_art if h.is_preprint]

    if contradictions:
        lit_score = 20.0
        lit_rationale = f"{len(contradictions)} independent publication(s) contain direct contradiction/artifact signals against the proposed mechanism."
        lit_outcome = "FAIL"
        hard_flags.append(
            HardFlag(
                code="DIRECT_LITERATURE_CONTRADICTION",
                severity="RED",
                title="Potential contradiction detected in literature",
                detail=f"{len(contradictions)} hit(s) in PubMed/Europe PMC signal refutation or artifact for the proposed mechanism.",
            )
        )
    elif len(prior_art) >= 2:
        lit_score = 30.0
        lit_rationale = f"{len(prior_art)} independent publications strongly overlap the proposed gene + mechanism (probable prior art / already described)."
        lit_outcome = "FAIL"
        hard_flags.append(
            HardFlag(
                code="PRIOR_ART_DUPLICATION",
                severity="RED",
                title="Strong prior-art overlap in published literature",
                detail=f"{len(prior_art)} independent papers match both the target entity and core claimed mechanism.",
            )
        )
    elif len(prior_art) == 1:
        lit_score = 65.0
        lit_rationale = (
            f"1 independent {'preprint' if preprint_prior else 'publication'} shows partial overlap with the proposed mechanism; expert novelty check required."
        )
        lit_outcome = "WARN"
        hard_flags.append(
            HardFlag(
                code="PARTIAL_PRIOR_ART",
                severity="YELLOW",
                title="Partial prior-art overlap requires expert review",
                detail="One independent publication/preprint matches key mechanism terms.",
            )
        )
    else:
        lit_score = 92.0
        lit_rationale = (
            f"Scanned {len(literature_hits)} independent PubMed/Europe PMC hits; no direct refutation or duplicate mechanism discovery found."
        )
        lit_outcome = "PASS"

    rule_checks.append(
        AuditRuleResult(
            rule_id="LIT-01",
            category="Prior Art & Refutation",
            description="Independent PubMed & Europe PMC/bioRxiv scan shows no refutation or duplicate prior discovery",
            outcome=lit_outcome,
            evidence_summary=lit_rationale,
        )
    )

    # ------------------------------------------------------------------
    # Dimension 4: Human Clinical Relevance (ClinVar)
    # ------------------------------------------------------------------
    if conjecture.is_human:
        if clinical.pathogenic_count + clinical.likely_pathogenic_count > 0:
            clin_score = 90.0
            clin_rationale = (
                f"High translational relevance: {clinical.pathogenic_count} pathogenic and "
                f"{clinical.likely_pathogenic_count} likely pathogenic ClinVar variants linked to {clinical.gene_symbol}."
            )
            clin_outcome = "PASS"
        elif clinical.total_clinvar_records > 0:
            clin_score = 70.0
            clin_rationale = (
                f"{clinical.total_clinvar_records} ClinVar entries exist for {clinical.gene_symbol}, "
                "without confirmed pathogenic classifications."
            )
            clin_outcome = "WARN"
        else:
            clin_score = 60.0
            clin_rationale = (
                f"No ClinVar variants currently associated with {clinical.gene_symbol}; "
                "human disease relevance remains unestablished."
            )
            clin_outcome = "WARN"
    else:
        clin_score = 0.0
        clin_rationale = f"N/A — Non-human organism ({conjecture.organism}); clinical weight redistributed."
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
    # Dimension 5: Experimental Maturity (In Silico vs. Preliminary Wet-Lab)
    # ------------------------------------------------------------------
    if conjecture.anthropic_validation_status == AnthropicValidationStatus.PRELIMINARY_WETLAB:
        mat_score = 88.0
        mat_rationale = (
            "Preliminary bench validation reported by Anthropic; independent third-party replication "
            "and full quantitative controls remain required."
        )
        mat_outcome = "PASS"
    elif conjecture.anthropic_validation_status == AnthropicValidationStatus.UNDER_INVESTIGATION:
        mat_score = 60.0
        mat_rationale = "Currently under experimental testing; no completed wet-lab proof yet."
        mat_outcome = "WARN"
    else:
        mat_score = 45.0
        mat_rationale = (
            "Purely computational / archival reanalysis (in silico) without new wet-lab experimental validation."
        )
        mat_outcome = "WARN"
        hard_flags.append(
            HardFlag(
                code="IN_SILICO_ONLY",
                severity="YELLOW",
                title="Computational-only hypothesis awaiting wet-lab proof",
                detail="No wet-lab validation has been performed yet; classified for expert review per regulatory rubric.",
            )
        )

    rule_checks.append(
        AuditRuleResult(
            rule_id="EXP-01",
            category="Experimental Maturity",
            description="Distinguishes purely computational predictions from preliminary wet-lab supported claims",
            outcome=mat_outcome,
            evidence_summary=mat_rationale,
        )
    )

    # ------------------------------------------------------------------
    # Aggregate Weighted Score & Traffic Light Decision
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
            name="Database Grounding & Novelty Gap",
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
            applicable=conjecture.is_human,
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
    has_red_flag = any(f.severity == "RED" for f in hard_flags)
    has_yellow_flag = any(f.severity == "YELLOW" for f in hard_flags)

    if has_red_flag or total_score < 45.0:
        light = TrafficLight.RED
        label = "RED — Contradiction, Prior Art, or Traceability Alert"
        verdict = (
            "Critical audit alert triggered. One or more hard flags (retracted/unresolved citations, "
            "direct refutation, ungrounded target, or duplicate prior art) prevent endorsement without "
            "substantive revision."
        )
    elif has_yellow_flag or total_score < 75.0:
        light = TrafficLight.YELLOW
        label = "YELLOW — Expert Review Required (In Silico / Partial Evidence)"
        verdict = (
            "Biologically plausible and traceable in public databases, but requires domain-expert "
            "review and bench validation before treating the mechanism as established (computational-only "
            "evidence, partial annotation, or minor prior-art overlap)."
        )
    else:
        light = TrafficLight.GREEN
        label = "GREEN — High Traceability & Strong Novelty Signal"
        verdict = (
            "High auditability across primary scientific databases and literature. Cited references "
            "resolve cleanly, no contradicting or duplicate prior art was detected, and biological "
            "grounding supports proceeding to independent wet-lab replication."
        )

    return ScoreBreakdown(
        total_score=total_score,
        traffic_light=light,
        traffic_light_label=label,
        executive_verdict=verdict,
        dimensions=dimensions,
        hard_flags=hard_flags,
        rule_checks=rule_checks,
    )
