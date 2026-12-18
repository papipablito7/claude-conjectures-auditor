"""Pydantic v2 output schemas for verification evidence, scoring, and audit dossiers."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from conjectures_auditor.models.conjecture import ConjectureInput


class CitationResolutionStatus(StrEnum):
    """Outcome of verifying a single citation referenced by Claude."""

    VERIFIED = "verified"
    VERIFIED_RETRACTED = "verified_retracted"
    NOT_FOUND = "not_found"
    UNRESOLVABLE_EXTERNAL = "unresolvable_external"  # e.g., thesis PDF or unindexed technical report
    ERROR = "error"


class LiteratureSignal(StrEnum):
    """Deterministic classification of an external literature hit relative to the conjecture."""

    PRIOR_ART_OVERLAP = "prior_art_overlap"
    POTENTIAL_CONTRADICTION = "potential_contradiction"
    SUPPORTING_CONTEXT = "supporting_context"
    BACKGROUND = "background"


class TrafficLight(StrEnum):
    """Regulatory-style traffic light classification."""

    GREEN = "GREEN"
    YELLOW = "YELLOW"
    RED = "RED"


class CitationAuditRecord(BaseModel):
    """Traceable verification result for a single cited reference."""

    raw_citation: str
    claimed_finding: str
    identifier_type: str = Field(
        default="none", description="pmid | pmcid | doi | url | none"
    )
    identifier_value: str | None = None
    status: CitationResolutionStatus
    resolved_title: str | None = None
    resolved_year: int | None = None
    resolved_journal: str | None = None
    resolved_pmid: str | None = None
    resolved_doi: str | None = None
    resolved_url: str | None = None
    is_retracted: bool = False
    keyword_overlap_score: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Token overlap between claimed finding and resolved title/abstract.",
    )
    notes: str = ""


class LiteratureHit(BaseModel):
    """A paper or preprint discovered during independent prior-art / refutation search."""

    source: str = Field(..., description="pubmed | europe_pmc")
    title: str
    journal: str | None = None
    year: int | None = None
    authors: str | None = None
    pmid: str | None = None
    pmcid: str | None = None
    doi: str | None = None
    url: str
    is_preprint: bool = False
    is_retracted: bool = False
    cited_by_count: int | None = None
    matched_query: str
    signal: LiteratureSignal = LiteratureSignal.BACKGROUND
    signal_reason: str = ""


class ProteinGeneRecord(BaseModel):
    """Resolved official database record for a target gene/protein from UniProtKB & NCBI Gene."""

    queried_entity: str
    organism_queried: str
    found_in_uniprot: bool = False
    uniprot_accession: str | None = None
    uniprot_entry_name: str | None = None
    uniprot_reviewed: bool | None = None
    uniprot_annotation_score: int | None = Field(default=None, ge=1, le=5)
    uniprot_protein_existence: str | None = None
    uniprot_protein_name: str | None = None
    uniprot_function_summary: str | None = None
    is_uncharacterized: bool = False
    go_terms: list[str] = Field(default_factory=list)
    interpro_domains: list[str] = Field(default_factory=list)
    uniprot_url: str | None = None
    alphafold_url: str | None = None

    found_in_ncbi_gene: bool = False
    ncbi_gene_id: str | None = None
    ncbi_official_symbol: str | None = None
    ncbi_description: str | None = None
    ncbi_gene_type: str | None = None
    ncbi_chromosome: str | None = None
    ncbi_summary: str | None = None
    ncbi_gene_url: str | None = None

    alignment_assessment: str = Field(
        default="unassessed",
        description="uncharacterized_gap | partially_annotated | well_characterized | novel_or_unindexed",
    )
    notes: str = ""


class ClinicalVariantSummary(BaseModel):
    """Clinical pathology and ClinVar summary (applicable to human conjectures)."""

    applicable: bool = False
    gene_symbol: str | None = None
    total_clinvar_records: int = 0
    pathogenic_count: int = 0
    likely_pathogenic_count: int = 0
    vus_count: int = 0
    associated_conditions: list[str] = Field(default_factory=list)
    sample_variant_ids: list[str] = Field(default_factory=list)
    clinvar_search_url: str | None = None
    notes: str = ""


class HardFlag(BaseModel):
    """Critical audit trigger capable of forcing a RED or YELLOW regulatory flag."""

    code: str
    severity: str = Field(..., description="RED | YELLOW")
    title: str
    detail: str


class AuditRuleResult(BaseModel):
    """Transparent pass/warn/fail record for each auditable rule in the scoring rubric."""

    rule_id: str
    category: str
    description: str
    outcome: str = Field(..., description="PASS | WARN | FAIL | NA")
    evidence_summary: str


class ScoreDimension(BaseModel):
    """Individual weighted component of the 0-100 Evidence & Traceability Index."""

    name: str
    key: str
    raw_score: float = Field(..., ge=0.0, le=100.0)
    weight: float = Field(..., ge=0.0, le=1.0)
    weighted_contribution: float = Field(..., ge=0.0, le=100.0)
    applicable: bool = True
    rationale: str


class ScoreBreakdown(BaseModel):
    """Complete deterministic scoring explanation and regulatory traffic light."""

    total_score: float = Field(..., ge=0.0, le=100.0)
    traffic_light: TrafficLight
    traffic_light_label: str
    executive_verdict: str
    dimensions: list[ScoreDimension]
    hard_flags: list[HardFlag] = Field(default_factory=list)
    rule_checks: list[AuditRuleResult] = Field(default_factory=list)


class WetLabRecommendation(BaseModel):
    """Structured recommendation of bench experiments required to validate or refute the claim."""

    validation_stage: str = Field(
        ...,
        description="e.g., 'Initial Functional Validation' or 'Independent Replication & Mechanistic Proof'",
    )
    priority_experiments: list[str]
    key_controls: list[str]
    falsification_criteria: list[str]
    estimated_assay_complexity: str


class AuditDossier(BaseModel):
    """Top-level auditable dossier combining input conjecture, evidence, score, and metadata."""

    conjecture: ConjectureInput
    conjecture_sha256: str
    run_id: int | None = None
    audited_at_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))
    tool_version: str = "0.1.0"
    queries_executed: list[str] = Field(default_factory=list)
    citations_checked: list[CitationAuditRecord] = Field(default_factory=list)
    literature_hits: list[LiteratureHit] = Field(default_factory=list)
    protein_gene_records: list[ProteinGeneRecord] = Field(default_factory=list)
    clinical_summary: ClinicalVariantSummary = Field(default_factory=ClinicalVariantSummary)
    score: ScoreBreakdown
    wetlab_plan: WetLabRecommendation
