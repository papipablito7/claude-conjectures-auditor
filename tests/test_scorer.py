"""Unit tests for deterministic 4-tier severity scoring: GREEN, AMBER, RED (confirmed), GRAY (technical error)."""

from __future__ import annotations

from conjectures_auditor.models import (
    CitationAuditRecord,
    CitationResolutionStatus,
    ClinicalVariantSummary,
    ConjectureInput,
    LiteratureHit,
    LiteratureSignal,
    ProteinGeneRecord,
    TrafficLight,
)
from conjectures_auditor.pipeline import score_audit_evidence


def _verified_cit() -> CitationAuditRecord:
    return CitationAuditRecord(
        raw_citation="Valid paper",
        claimed_finding="Valid finding",
        identifier_type="doi",
        identifier_value="10.1000/valid",
        status=CitationResolutionStatus.VERIFIED,
        resolved_registry="europe_pmc",
        keyword_overlap_score=0.7,
    )


def _grounded_protein(uncharacterized: bool = True) -> ProteinGeneRecord:
    return ProteinGeneRecord(
        queried_entity="ebgA",
        organism_queried="E. coli",
        found_in_uniprot=True,
        uniprot_accession="P06864",
        is_uncharacterized=uncharacterized,
        alignment_assessment="uncharacterized_gap" if uncharacterized else "partially_annotated",
    )


def test_green_traffic_light_for_well_grounded_wetlab_supported_conjecture(
    sample_bacteria_conjecture: ConjectureInput,
) -> None:
    score = score_audit_evidence(
        conjecture=sample_bacteria_conjecture,
        citations=[_verified_cit()],
        literature_hits=[],
        protein_records=[_grounded_protein(uncharacterized=False)],
        clinical=ClinicalVariantSummary(applicable=False),
    )
    assert score.traffic_light == TrafficLight.GREEN
    assert score.audit_confidence == "HIGH"
    assert score.total_score >= 75.0
    assert len(score.hard_flags) == 0
    assert abs(sum(d.weight for d in score.dimensions) - 1.0) < 1e-6


def test_amber_manual_review_for_computational_only_and_erratum(
    sample_human_conjecture: ConjectureInput,
) -> None:
    erratum_cit = CitationAuditRecord(
        raw_citation="Study with erratum",
        claimed_finding="Some finding",
        identifier_type="doi",
        identifier_value="10.1000/erratum",
        status=CitationResolutionStatus.VERIFIED_ERRATUM,
        has_erratum=True,
        keyword_overlap_score=0.6,
    )
    score = score_audit_evidence(
        conjecture=sample_human_conjecture,
        citations=[_verified_cit(), erratum_cit],
        literature_hits=[],
        protein_records=[_grounded_protein(uncharacterized=True)],
        clinical=ClinicalVariantSummary(applicable=True, gene_symbol="LINC03112"),
    )
    assert score.traffic_light == TrafficLight.AMBER
    codes = {f.code for f in score.hard_flags}
    assert "IN_SILICO_ONLY" in codes
    assert "CITATION_ERRATUM" in codes
    assert all(f.severity == "AMBER" for f in score.hard_flags)


def test_gray_technical_error_separates_api_timeout_from_red_alert(
    sample_bacteria_conjecture: ConjectureInput,
) -> None:
    timeout_cit = CitationAuditRecord(
        raw_citation="Valid paper timed out",
        claimed_finding="Valid claim",
        identifier_type="doi",
        identifier_value="10.1093/nar/gkx661",
        status=CitationResolutionStatus.TECHNICAL_ERROR,
        notes="Crossref timeout",
    )
    score = score_audit_evidence(
        conjecture=sample_bacteria_conjecture,
        citations=[_verified_cit(), timeout_cit],
        literature_hits=[],
        protein_records=[_grounded_protein()],
        clinical=ClinicalVariantSummary(applicable=False),
    )
    assert score.traffic_light == TrafficLight.GRAY
    assert score.audit_confidence == "DEGRADED_TECHNICAL_ERROR"
    assert any(f.code == "API_TECHNICAL_ERROR" and f.severity == "GRAY" for f in score.hard_flags)


def test_red_confirmed_alert_on_retracted_citation(
    sample_bacteria_conjecture: ConjectureInput,
) -> None:
    retracted = CitationAuditRecord(
        raw_citation="Retracted study",
        claimed_finding="Key claim",
        identifier_type="doi",
        identifier_value="10.9999/retracted",
        status=CitationResolutionStatus.VERIFIED_RETRACTED,
        is_retracted=True,
    )
    score = score_audit_evidence(
        conjecture=sample_bacteria_conjecture,
        citations=[_verified_cit(), retracted],
        literature_hits=[],
        protein_records=[_grounded_protein()],
        clinical=ClinicalVariantSummary(applicable=False),
    )
    assert score.traffic_light == TrafficLight.RED
    assert any(f.code == "RETRACTED_CITATION" and f.severity == "RED" for f in score.hard_flags)


def test_red_confirmed_alert_on_confirmed_404_identifier(
    sample_bacteria_conjecture: ConjectureInput,
) -> None:
    fake = CitationAuditRecord(
        raw_citation="Hallucinated study 2024",
        claimed_finding="Fake claim",
        identifier_type="doi",
        identifier_value="10.9999/does-not-exist",
        status=CitationResolutionStatus.NOT_FOUND_CONFIRMED,
    )
    score = score_audit_evidence(
        conjecture=sample_bacteria_conjecture,
        citations=[fake],
        literature_hits=[],
        protein_records=[_grounded_protein()],
        clinical=ClinicalVariantSummary(applicable=False),
    )
    assert score.traffic_light == TrafficLight.RED
    assert any(
        f.code == "CONFIRMED_MISSING_IDENTIFIER" and f.severity == "RED"
        for f in score.hard_flags
    )


def test_red_confirmed_alert_on_direct_literature_contradiction(
    sample_bacteria_conjecture: ConjectureInput,
) -> None:
    contradiction = LiteratureHit(
        source="pubmed",
        title="EbgA fails to cleave galactosyl-hydroxylysine in vivo",
        pmid="87654321",
        url="https://pubmed.ncbi.nlm.nih.gov/87654321/",
        matched_query="ebgA",
        signal=LiteratureSignal.POTENTIAL_CONTRADICTION,
        signal_reason="Explicit refutation phrase.",
    )
    score = score_audit_evidence(
        conjecture=sample_bacteria_conjecture,
        citations=[_verified_cit()],
        literature_hits=[contradiction],
        protein_records=[_grounded_protein()],
        clinical=ClinicalVariantSummary(applicable=False),
    )
    assert score.traffic_light == TrafficLight.RED
    assert any(
        f.code == "DIRECT_LITERATURE_CONTRADICTION" and f.severity == "RED"
        for f in score.hard_flags
    )
