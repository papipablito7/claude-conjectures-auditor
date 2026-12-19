"""Pydantic v2 input schemas representing structured cards from Anthropic's Claude Conjectures."""

from __future__ import annotations

import hashlib
import json
from enum import StrEnum

from pydantic import BaseModel, Field, HttpUrl


class MechanismCategory(StrEnum):
    """High-level biological mechanism classification used for query & wet-lab routing."""

    ENZYME_SUBSTRATE = "enzyme_substrate"
    RNA_GUIDED_NUCLEASE = "rna_guided_nuclease"
    UNCHARACTERIZED_GENE = "uncharacterized_gene"
    RNA_SPLICING = "rna_splicing"
    PROTEIN_SPLICING_INTEIN = "protein_splicing_intein"
    GENETIC_CODE = "genetic_code"
    OTHER = "other"


class AnthropicValidationStatus(StrEnum):
    """Validation status disclosed on conjectures.claude.com."""

    COMPUTATIONAL_ONLY = "computational_only"
    PRELIMINARY_WETLAB = "preliminary_wetlab_by_anthropic"
    UNDER_INVESTIGATION = "being_tested"
    UNKNOWN = "unknown"


class TargetEntity(BaseModel):
    """Primary gene, protein, or structural entity targeted by a conjecture."""

    gene_symbol: str | None = Field(default=None, description="Official or candidate gene symbol.")
    protein_name: str | None = Field(default=None, description="Protein or family name.")
    uniprot_accession: str | None = Field(default=None, description="Known UniProtKB accession.")
    ncbi_gene_id: str | None = Field(default=None, description="NCBI Gene numeric ID if known.")
    ensembl_id: str | None = Field(default=None, description="Ensembl gene or transcript ID.")
    genbank_or_refseq: str | None = Field(
        default=None, description="GenBank or RefSeq protein/nucleotide accession."
    )
    pdb_ids: list[str] = Field(default_factory=list, description="Reference PDB IDs if cited.")
    aliases: list[str] = Field(default_factory=list, description="Alternate symbols or locus tags.")
    domains_or_motifs: list[str] = Field(
        default_factory=list, description="Protein families, domains, or catalytic motifs."
    )
    is_primary: bool = Field(
        default=True,
        description="Whether this entity is the primary biological subject of the conjecture.",
    )


class CitedReference(BaseModel):
    """A literature citation referenced in a Claude Conjecture card."""

    raw_citation: str = Field(..., min_length=3, description="Citation text as listed in catalog.")
    pmid: str | None = Field(default=None, description="PubMed ID if available.")
    pmcid: str | None = Field(default=None, description="PubMed Central ID (e.g., PMC11725403).")
    doi: str | None = Field(default=None, description="Digital Object Identifier without URL prefix.")
    url: str | None = Field(default=None, description="Direct reference URL if non-DOI.")
    year: int | None = Field(default=None, ge=1800, le=2100)
    claimed_finding: str = Field(
        ..., min_length=3, description="What the conjecture claims this reference supports."
    )


class ConjectureInput(BaseModel):
    """Canonical structured record for a single entry from conjectures.claude.com."""

    conjecture_id: str = Field(
        ...,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Stable internal audit ID (e.g., CONJ-032-EBG).",
    )
    catalog_slug: str = Field(
        ..., description="Official numeric/string slug on conjectures.claude.com (e.g., '32')."
    )
    catalog_order: int = Field(
        default=0,
        ge=0,
        description="Official 1-based display order within Anthropic's Catalog I (Chapter I -> VIII).",
    )
    chapter_number: int = Field(
        default=0,
        ge=0,
        le=20,
        description="Official numeric chapter order (1-8) in Catalog I.",
    )
    catalog_chapter: str = Field(..., description="Chapter and conjecture label from Catalog I.")
    catalog_version_date: str | None = Field(
        default=None, description="Version date published on the conjecture page."
    )
    catalog_url: HttpUrl | None = Field(
        default=None, description="Canonical URL on conjectures.claude.com."
    )
    title: str = Field(..., min_length=5)
    organism: str = Field(..., min_length=2)
    organism_group: str = Field(
        default="Other",
        description="Catalog organism filter bucket (Bacteria, Phages, Humans, etc.).",
    )
    taxonomy_id: int | None = Field(default=None, description="NCBI Taxonomy ID when specific.")
    is_human: bool = Field(
        default=False,
        description="Whether human clinical/ClinVar relevance checks apply.",
    )
    topics: list[str] = Field(default_factory=list, description="Official topic tags from catalog.")
    mechanism_category: MechanismCategory = Field(default=MechanismCategory.OTHER)
    patent_disclosure: str | None = Field(
        default=None, description="Patent filing disclosure from Anthropic if present."
    )
    summary_hypothesis: str = Field(..., min_length=10)
    proposed_mechanism: str = Field(..., min_length=10)
    bioinformatic_evidence: list[str] = Field(default_factory=list, min_length=1)
    anthropic_validation_status: AnthropicValidationStatus = Field(
        default=AnthropicValidationStatus.COMPUTATIONAL_ONLY
    )
    anthropic_validation_summary: str | None = Field(
        default=None,
        description="Summary of preliminary wet-lab results reported by Anthropic, if any.",
    )
    limitations_noted_by_anthropic: list[str] = Field(default_factory=list)
    targets: list[TargetEntity] = Field(..., min_length=1)
    data_accessions: list[str] = Field(
        default_factory=list,
        description="Public repository accessions cited in catalog data blocks (RefSeq, SRA, GEO, BioProject, PRIDE, PDB, Ensembl).",
    )
    cited_references: list[CitedReference] = Field(default_factory=list)
    search_keywords: list[str] = Field(
        ...,
        min_length=1,
        description="Core mechanism/substrate terms used for prior-art & refutation searches.",
    )
    prior_art_query_terms: list[str] = Field(
        default_factory=list,
        description="Targeted phrases representing the exact claimed novel mechanism.",
    )

    def content_sha256(self) -> str:
        """Deterministic SHA-256 hash of canonical JSON payload for reproducibility."""
        canonical = json.dumps(
            self.model_dump(mode="json"),
            sort_keys=True,
            ensure_ascii=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
