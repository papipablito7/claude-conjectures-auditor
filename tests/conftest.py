"""Shared pytest fixtures for offline deterministic testing."""

from __future__ import annotations

from pathlib import Path

import pytest

from conjectures_auditor.config import AuditorSettings
from conjectures_auditor.models import (
    AnthropicValidationStatus,
    AuditDossier,
    CitationAuditRecord,
    CitationResolutionStatus,
    CitedReference,
    ClinicalVariantSummary,
    ConjectureInput,
    LiteratureHit,
    LiteratureSignal,
    MechanismCategory,
    ProteinGeneRecord,
    TargetEntity,
)
from conjectures_auditor.pipeline import generate_wetlab_plan, score_audit_evidence


@pytest.fixture
def tmp_settings(tmp_path: Path) -> AuditorSettings:
    return AuditorSettings(
        ncbi_email="test@example.com",
        cache_db_path=tmp_path / "cache.db",
        audit_db_path=tmp_path / "audit.db",
        reports_dir=tmp_path / "reports",
    )


@pytest.fixture
def sample_bacteria_conjecture() -> ConjectureInput:
    return ConjectureInput(
        conjecture_id="CONJ-032-EBG",
        catalog_slug="32",
        catalog_chapter="Catalog I > Chapter VII > Conjecture I",
        catalog_version_date="2026-12-17",
        catalog_url="https://conjectures.claude.com/genome-gazing/32",
        title="The natural substrate of E. coli Ebg may be galactosyl-hydroxylysine",
        organism="Escherichia coli K-12 MG1655",
        organism_group="Bacteria",
        taxonomy_id=83333,
        is_human=False,
        topics=["Enzymes and metabolism", "Bacteria"],
        mechanism_category=MechanismCategory.ENZYME_SUBSTRATE,
        summary_hypothesis="EbgAC may cleave galactosyl-hydroxylysine derived from host collagen.",
        proposed_mechanism="YgjK trims glucose, YgjI imports Gal-Hyl, and EbgAC cleaves it.",
        bioinformatic_evidence=["Co-localized operon on NC_000913.3."],
        anthropic_validation_status=AnthropicValidationStatus.PRELIMINARY_WETLAB,
        anthropic_validation_summary="Purified EbgAC cleaved 10 mM Gal-Hyl on TLC.",
        limitations_noted_by_anthropic=["Unreplicated TLC run at 10 mM."],
        targets=[
            TargetEntity(
                gene_symbol="ebgA",
                protein_name="EbgA",
                uniprot_accession="P06864",
                is_primary=True,
            )
        ],
        cited_references=[
            CitedReference(
                raw_citation="Hartl and Hall 1974, Nature.",
                doi="10.1038/248152a0",
                year=1974,
                claimed_finding="Second naturally occurring beta-galactosidase in E. coli.",
            )
        ],
        search_keywords=["galactosyl-hydroxylysine", "ebgA"],
        prior_art_query_terms=["galactosyl-hydroxylysine", "collagen"],
    )


@pytest.fixture
def sample_human_conjecture() -> ConjectureInput:
    return ConjectureInput(
        conjecture_id="CONJ-025-LINC03112",
        catalog_slug="25",
        catalog_chapter="Catalog I > Chapter VIII > Conjecture IV",
        catalog_url="https://conjectures.claude.com/genome-gazing/25",
        title="Human LINC03112 may encode a conserved vertebrate peptide",
        organism="Homo sapiens",
        organism_group="Humans",
        taxonomy_id=9606,
        is_human=True,
        topics=["Gene evolution", "Humans"],
        mechanism_category=MechanismCategory.UNCHARACTERIZED_GENE,
        summary_hypothesis="LINC03112 contains a conserved 42-codon transmembrane ORF.",
        proposed_mechanism="Translated independently in human brain neurons as a microprotein.",
        bioinformatic_evidence=["Conserved in 595/706 vertebrate species."],
        anthropic_validation_status=AnthropicValidationStatus.COMPUTATIONAL_ONLY,
        limitations_noted_by_anthropic=["Ribosome footprints do not prove function."],
        targets=[
            TargetEntity(
                gene_symbol="LINC03112",
                uniprot_accession="A0AAV1H1H8",
                is_primary=True,
            )
        ],
        cited_references=[
            CitedReference(
                raw_citation="Nelson et al. 2016, Science.",
                doi="10.1126/science.aad4076",
                year=2016,
                claimed_finding="lncRNA-encoded transmembrane peptide regulating SERCA.",
            )
        ],
        search_keywords=["LINC03112", "microprotein"],
        prior_art_query_terms=["LINC03112", "microprotein"],
    )


@pytest.fixture
def sample_dossier(sample_bacteria_conjecture: ConjectureInput) -> AuditDossier:
    citations = [
        CitationAuditRecord(
            raw_citation="Hartl and Hall 1974, Nature.",
            claimed_finding="Second naturally occurring beta-galactosidase in E. coli.",
            identifier_type="doi",
            identifier_value="10.1038/248152a0",
            status=CitationResolutionStatus.VERIFIED,
            resolved_title="Second naturally occurring beta-galactosidase in E. coli",
            resolved_year=1974,
            resolved_journal="Nature",
            resolved_pmid="4593691",
            resolved_doi="10.1038/248152a0",
            resolved_url="https://doi.org/10.1038/248152a0",
            keyword_overlap_score=0.85,
            notes="Verified.",
        )
    ]
    hits = [
        LiteratureHit(
            source="pubmed",
            title="Evolution of the ebg operon in E. coli",
            journal="J Bacteriol",
            year=2003,
            pmid="12345678",
            url="https://pubmed.ncbi.nlm.nih.gov/12345678/",
            matched_query="ebgA",
            signal=LiteratureSignal.BACKGROUND,
            signal_reason="Background literature.",
        )
    ]
    proteins = [
        ProteinGeneRecord(
            queried_entity="ebgA",
            organism_queried="Escherichia coli K-12 MG1655",
            found_in_uniprot=True,
            uniprot_accession="P06864",
            uniprot_reviewed=True,
            uniprot_annotation_score=3,
            uniprot_protein_name="Evolved beta-galactosidase subunit alpha",
            uniprot_function_summary="Natural substrate is unknown.",
            is_uncharacterized=False,
            uniprot_url="https://www.uniprot.org/uniprotkb/P06864",
            alphafold_url="https://alphafold.ebi.ac.uk/entry/P06864",
            found_in_ncbi_gene=True,
            ncbi_gene_id="947577",
            ncbi_official_symbol="ebgA",
            ncbi_gene_url="https://www.ncbi.nlm.nih.gov/gene/947577",
            alignment_assessment="partially_annotated",
            notes="Natural substrate explicitly open.",
        )
    ]
    clinical = ClinicalVariantSummary(applicable=False, notes="Non-human organism.")
    score = score_audit_evidence(
        conjecture=sample_bacteria_conjecture,
        citations=citations,
        literature_hits=hits,
        protein_records=proteins,
        clinical=clinical,
    )
    wetlab = generate_wetlab_plan(
        conjecture=sample_bacteria_conjecture,
        protein_records=proteins,
        clinical=clinical,
        score=score,
    )
    return AuditDossier(
        conjecture=sample_bacteria_conjecture,
        conjecture_sha256=sample_bacteria_conjecture.content_sha256(),
        queries_executed=["Crossref lookup: 10.1038/248152a0"],
        citations_checked=citations,
        literature_hits=hits,
        protein_gene_records=proteins,
        clinical_summary=clinical,
        score=score,
        wetlab_plan=wetlab,
    )
