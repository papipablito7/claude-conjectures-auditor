"""Unit tests for deterministic scoring rubric, adaptive weights, and RED/YELLOW/GREEN traffic lights."""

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
    assert score.total_score >= 75.0
    assert len(score.hard_flags) == 0
    # Verify non-human adaptive weights sum to 1.0 and clinical weight is 0
    assert abs(sum(d.weight for d in score.dimensions) - 1.0) < 1e-6
    clin_dim = next(d for d in score.dimensions if d.key == "clinical_relevance")
    assert clin_dim.applicable is False
    assert clin_dim.weight == 0.0


def test_yellow_traffic_light_for_computational_only_human_conjecture(
    sample_human_conjecture: ConjectureInput,
) -> None:
    score = score_audit_evidence(
        conjecture=sample_human_conjecture,
        citations=[_verified_cit()],
        literature_hits=[],
        protein_records=[_grounded_protein(uncharacterized=True)],
        clinical=ClinicalVariantSummary(applicable=True, gene_symbol="LINC03112"),
    )
    assert score.traffic_light == TrafficLight.YELLOW
    assert any(f.code == "IN_SILICO_ONLY" for f in score.hard_flags)
    clin_dim = next(d for d in score.dimensions if d.key == "clinical_relevance")
    assert clin_dim.applicable is True
    assert clin_dim.weight == 0.15


def test_red_hard_flag_on_retracted_citation(sample_bacteria_conjecture: ConjectureInput) -> None:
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
    assert any(f.code == "RETRACTED_CITATION" for f in score.hard_flags)


def test_red_hard_flag_on_hallucinated_citations(
    sample_bacteria_conjecture: ConjectureInput,
) -> None:
    fake = CitationAuditRecord(
        raw_citation="Hallucinated study 2024",
        claimed_finding="Fake claim",
        identifier_type="pmid",
        identifier_value="999999999",
        status=CitationResolutionStatus.NOT_FOUND,
    )
    score = score_audit_evidence(
        conjecture=sample_bacteria_conjecture,
        citations=[fake],
        literature_hits=[],
        protein_records=[_grounded_protein()],
        clinical=ClinicalVariantSummary(applicable=False),
    )
    assert score.traffic_light == TrafficLight.RED
    assert any(f.code == "HALLUCINATED_CITATION" for f in score.hard_flags)


def test_red_hard_flag_on_direct_literature_contradiction(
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
    assert any(f.code == "DIRECT_LITERATURE_CONTRADICTION" for f in score.hard_flags)
