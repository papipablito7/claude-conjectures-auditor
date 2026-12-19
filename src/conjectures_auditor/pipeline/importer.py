"""Official catalog importer fetching all 270 conjectures from https://conjectures.claude.com/."""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import httpx

from conjectures_auditor.config import AuditorSettings
from conjectures_auditor.models import (
    AnthropicValidationStatus,
    CitedReference,
    ConjectureInput,
    MechanismCategory,
    TargetEntity,
)

CATALOG_BASE_URL = "https://conjectures.claude.com"
INDEX_JSON_URL = f"{CATALOG_BASE_URL}/data/index.json"

ORGANISM_GROUPS = (
    "Humans",
    "Vertebrates",
    "Invertebrates",
    "Plants",
    "Fungi",
    "Protists and algae",
    "Eukaryotic viruses",
    "Phages",
    "Archaea",
    "Bacteria",
)

GENERIC_TOPICS = {
    "Microbes",
    "Genes and RNA",
    "Proteins",
    "Genomes",
    "DNA reads",
    "RNA reads",
    "Mass spectra",
    "Structures",
    "Metabolism",
    "Molecular biology",
    "Microbiology",
    "Biochemistry",
    "Evolution",
    "Cell biology",
    "Genetics",
    "Genomics",
    "Bioinformatics",
    "Virology",
    "Immunology",
    "Neuroscience",
    "Animals",
    # Broad catalog filter tags & habitats excluded from specific prior-art phrases
    "RNA editing",
    "RNA processing",
    "Code and translation",
    "Gene regulation",
    "DNA modification",
    "Genome rearrangement",
    "Chromosome biology",
    "RNA-guided systems",
    "DNA/RNA binding",
    "Mobile elements",
    "Horizontal transfer",
    "Gene evolution",
    "Immunity and defense",
    "Organelles and symbiosis",
    "Enzymes and metabolism",
    "Protein structure",
    "Signaling and physiology",
    "CRISPR",
    "CRISPR-Cas",
    "Soil",
    "Marine",
    "Freshwater",
    "Gut",
    "Ocean",
    "Enzymes",
    "Genetic code",
    "Genetic code and translation",
    *ORGANISM_GROUPS,
}

# Common biology/tech acronyms excluded from heuristic gene symbol extraction
NON_GENE_TOKENS = {
    "DNA", "RNA", "MRNA", "TRNA", "RRNA", "LNCRNA", "NCRNA", "DSRNA", "SSDNA", "DSDNA",
    "SNRNA", "SNORNA", "MIRNA", "SIRNA", "PIRNA", "CRRNA", "TRACRRNA", "GRNA", "SGRNA",
    "ORF", "ORFS", "UORF", "SORF", "UTR", "CDS", "ATP", "GTP", "CTP", "UTP", "NAD", "NADH",
    "PCR", "RT", "QPCR", "CRISPR", "CAS", "PAM", "LTR", "LINE", "SINE", "TIR", "ITS",
    "PDB", "SRA", "GEO", "ENA", "NCBI", "PRIDE", "GTEX", "HGNC", "OMIM", "VUS", "SNP",
    "CNV", "GWAS", "CNS", "ALS", "HBV", "HCV", "HIV", "SARS", "COVID", "NMR", "TLC",
    "HMM", "BLAST", "DALI", "MSA", "PCA", "AUC", "FDR", "LOD", "RNASEQ", "RIBOSEQ",
    "GAA", "GAG", "UAA", "UAG", "UGA", "AUG", "CG", "GC", "AT", "TA", "UU", "UA", "UG",
    "III", "II", "IV", "VI", "VII", "VIII", "IX", "XI", "XII", "FIG", "TABLE", "REF",
    "DOI", "URL", "PDF", "USA", "DOE", "NIH", "JGI", "MIT", "UK", "EU", "H9", "H1",
    "K12", "MG1655", "GRCH38", "HG38", "T2T", "CHM13", "A549", "HEK293", "HELA", "HAP1",
    "CHESS", "GENCODE", "MANE", "REFSEQ", "GENBANK", "UNIPROT", "PFAM", "INTERPRO",
    "ALPHAFOLD", "FOLDSEEK", "INFERNAL", "DIAMOND", "HMMER", "PUREXPRESS", "TRIZOL",
    "PRJNA", "PRJEB", "PRJDB", "GCF", "GCA", "MRI", "FMRI", "EEG", "MEG", "EM", "CRYO",
    "CPU", "GPU", "LLM", "AI", "ML", "MS", "LC", "UV", "IR", "PH", "TM",
    "GIY", "YIG", "NLR", "TALE", "MHC", "CD8", "EGF", "HNH",
}

CURATED_TARGET_OVERRIDES: dict[str, list[dict[str, Any]]] = {
    "32": [
        {
            "gene_symbol": "ebgA",
            "protein_name": "Evolved beta-galactosidase subunit alpha (EbgA)",
            "uniprot_accession": "P06864",
            "genbank_or_refseq": "NC_000913.3",
            "aliases": ["b3076", "Ebg", "EbgAC"],
            "domains_or_motifs": ["Glycoside hydrolase family 2 (GH2)", "E512 nucleophile"],
            "is_primary": True,
        },
        {
            "gene_symbol": "ygjK",
            "protein_name": "Glucosidase YgjK (GH63)",
            "uniprot_accession": "P42592",
            "genbank_or_refseq": "NC_000913.3",
            "aliases": ["b3080"],
            "domains_or_motifs": ["Glycoside hydrolase family 63 (GH63)"],
            "is_primary": False,
        },
    ],
    "31": [
        {
            "gene_symbol": "gp138",
            "protein_name": "FRIDGE phage RuvC-like dual-guide endonuclease (gp138)",
            "genbank_or_refseq": "QIG57856.1",
            "pdb_ids": ["8WT6", "9MTY"],
            "aliases": ["FRIDGE", "PauloDiaboli gp138", "MN908685.1"],
            "domains_or_motifs": ["RuvC nuclease domain", "Dual 5-nt RNA guide"],
            "is_primary": True,
        }
    ],
    "25": [
        {
            "gene_symbol": "LINC03112",
            "protein_name": "Putative 42-aa conserved microprotein encoded by LINC03112",
            "uniprot_accession": "A0AAV1H1H8",
            "ensembl_id": "ENSG00000289007",
            "aliases": ["URS000226DBC9", "EAW98694.1"],
            "domains_or_motifs": ["42-aa conserved microprotein", "23-aa transmembrane helix"],
            "is_primary": True,
        },
        {
            "gene_symbol": "DHRSX",
            "protein_name": "Dehydrogenase/reductase SDR family member on chromosome X",
            "aliases": ["dhrsx"],
            "is_primary": False,
        },
    ],
    "26": [
        {
            "gene_symbol": "RNASEL",
            "protein_name": "2-5A-dependent ribonuclease (RNase L)",
            "uniprot_accession": "Q05823",
            "aliases": ["RNS4", "PRCA1", "HPC1"],
            "domains_or_motifs": ["Ankyrin repeats", "KEN endoribonuclease domain"],
            "is_primary": True,
        },
        {
            "gene_symbol": "RTCB",
            "protein_name": "RNA-splicing ligase RtcB homolog",
            "uniprot_accession": "Q9Y3I0",
            "aliases": ["HSPC117", "C22orf28"],
            "is_primary": False,
        },
    ],
}

ROMAN_CHAPTERS = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII", 8: "VIII"}


@dataclass
class CatalogFetchSummary:
    """Result summary for fetching and parsing the official catalog."""

    total_in_index: int
    written_files: int
    failed_slugs: list[str]
    output_dir: Path


def _strip_md(text: str) -> str:
    """Remove lightweight Markdown formatting (italics, bold, links, citations)."""
    cleaned = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", text)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = cleaned.replace("**", "").replace("__", "").replace("*", "").replace("`", "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _infer_mechanism_category(section_id: str, topics: list[str], title: str) -> MechanismCategory:
    t_lower = title.lower()
    topic_set = {t.lower() for t in topics}
    if "intein" in t_lower:
        return MechanismCategory.PROTEIN_SPLICING_INTEIN
    if section_id == "genetic-codes" or "code and translation" in topic_set and "codon" in t_lower:
        return MechanismCategory.GENETIC_CODE
    if section_id == "gene-editors" or "rna-guided systems" in topic_set:
        return MechanismCategory.RNA_GUIDED_NUCLEASE
    if section_id == "splicing" or "splic" in t_lower or "religat" in t_lower or "rna processing" in topic_set:
        return MechanismCategory.RNA_SPLICING
    if "enzymes and metabolism" in topic_set or "enzyme" in t_lower or "substrate" in t_lower:
        return MechanismCategory.ENZYME_SUBSTRATE
    if any(w in t_lower for w in ("noncoding", "uncharacterized", "peptide", "microprotein", "orf", "overlooked")):
        return MechanismCategory.UNCHARACTERIZED_GENE
    return MechanismCategory.OTHER


def _infer_organism_and_group(
    topics: list[str], title: str, card_text: str
) -> tuple[str, str, bool, int | None]:
    topic_set = set(topics)
    is_human = "Humans" in topic_set
    organism_group = "Other"
    for grp in ORGANISM_GROUPS:
        if grp in topic_set:
            organism_group = grp
            break

    if is_human:
        return "Homo sapiens", "Humans", True, 9606

    # Prefer italicized binomial species name in title or card (e.g., *Escherichia coli*)
    for source_text in (title, card_text):
        m = re.search(r"\*([A-Z][a-z]+ [a-z][a-z0-9-]+(?:\s+[A-Za-z0-9-]+)?)\*", source_text)
        if m:
            species = m.group(1).strip()
            tax_id = 83333 if species.lower().startswith("escherichia coli") else None
            return species, organism_group, False, tax_id

    # Avoid misclassifying generic English topic phrases (e.g., "Repeat proteins", "Mobile genetic elements") as species
    non_species_words = (
        "protein", "gene", "genetic", "mobile", "repeat", "splicing", "rna", "dna", "codon",
        "editing", "element", "fold", "gain", "loss", "repair", "replication", "immune",
        "transposon", "intron", "exon", "guide", "nuclease", "enzyme", "metabolism",
    )
    for topic in topics:
        if topic in GENERIC_TOPICS:
            continue
        t_low = topic.lower()
        if any(w in t_low for w in non_species_words):
            continue
        if re.match(r"^[A-Z][a-z]+(\s+[a-z]{3,}|\s+phage|\s+virus|\s+K-12)", topic):
            tax_id = 83333 if t_low.startswith("escherichia coli") else None
            return topic[:100], organism_group, False, tax_id

    return organism_group, organism_group, False, None


def _parse_references_block(markdown: str) -> list[CitedReference]:
    """Parse numbered markdown references from Anthropic's `refs` block."""
    refs: list[CitedReference] = []
    # Split on numbered list items at start of line
    entries = re.split(r"(?m)^\s*\d+\.\s+", markdown.strip())
    for raw_entry in entries:
        entry = raw_entry.strip()
        if len(entry) < 10:
            continue

        # Extract URLs from markdown links or bare URLs
        urls = re.findall(r"\((https?://[^)\s]+)\)", entry)
        if not urls:
            urls = re.findall(r"(https?://[^\s)\]]+)", entry)

        doi: str | None = None
        pmcid: str | None = None
        pmid: str | None = None
        ext_url: str | None = urls[0] if urls else None

        for u in urls:
            clean_u = u.rstrip(".,;:")
            m_doi = re.search(r"doi\.org/(10\.\d{4,9}/[^\s)\]]+)", clean_u, re.IGNORECASE)
            if m_doi and not doi:
                doi = unquote(m_doi.group(1)).rstrip(".,;:")
            m_pmc = re.search(r"(PMC\d+)", clean_u, re.IGNORECASE)
            if m_pmc and not pmcid:
                pmcid = m_pmc.group(1).upper()
            m_pmid = re.search(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)", clean_u, re.IGNORECASE)
            if m_pmid and not pmid:
                pmid = m_pmid.group(1)

        # Remove trailing [Link](...) from display text
        text_no_links = re.sub(r"\[Link\]\([^)]+\)", "", entry)
        text_clean = _strip_md(text_no_links)

        m_year = re.search(r"\b((?:19|20)\d{2})\b", text_clean[:120])
        year = int(m_year.group(1)) if m_year else None

        # Split citation header vs claimed finding after closing quote (“...”) or ("...")
        claimed = ""
        m_quote = re.search(r"[”\"](.+)$", text_clean)
        if m_quote:
            claimed = m_quote.group(1).strip(" .")
            raw_cit = text_clean[: m_quote.start() + 1].strip()
        else:
            raw_cit = text_clean[:240]
            claimed = text_clean

        if len(claimed) < 8:
            claimed = raw_cit

        refs.append(
            CitedReference(
                raw_citation=raw_cit[:350],
                pmid=pmid,
                pmcid=pmcid,
                doi=doi,
                url=ext_url if not (doi or pmid or pmcid) else None,
                year=year,
                claimed_finding=claimed[:500],
            )
        )
    return refs


def _extract_limitations(blocks: list[dict[str, Any]]) -> list[str]:
    limitations: list[str] = []
    for bl in blocks:
        md = str(bl.get("markdown") or "")
        for m in re.finditer(r"\*\*Limitations?\.?\*\*\s*(.+?)(?=\n\n|\n-\s+\*\*|\Z)", md, re.DOTALL):
            text = _strip_md(m.group(1))
            if text and len(text) > 10:
                limitations.append(text[:600])
    if not limitations:
        limitations.append("Computational conjecture from Anthropic Catalog I awaiting independent experimental replication.")
    return limitations[:8]


def _extract_data_accessions(blocks: list[dict[str, Any]]) -> tuple[list[str], list[str], list[str], list[str]]:
    """Extract repository accessions, UniProt IDs, Ensembl IDs, and PDB IDs from data/evidence blocks."""
    text = "\n".join(str(b.get("markdown") or "") for b in blocks if b.get("label") in ("data", "evidence", "validation", "summary"))

    uniprots = sorted(set(re.findall(r"uniprot\.org/uniprotkb/([A-Z0-9]{6,10})", text)))
    ensembls = sorted(set(re.findall(r"\b(ENS[A-Z]{0,5}[GTPE]\d{11})\b", text)))
    pdbs = sorted(
        set(
            re.findall(r"rcsb\.org/structure/([0-9][A-Z0-9]{3})", text, re.IGNORECASE)
            + re.findall(r"\bPDB[:\s]+([0-9][A-Z0-9]{3})\b", text)
        )
    )
    repo_accs = sorted(
        set(
            re.findall(
                r"\b((?:NC|NM|NP|XM|XP|WP|GCF|GCA)_\d+(?:\.\d+)?|PRJ[A-Z]{2}\d+|GSE\d+|GSM\d+|SRP\d+|SRR\d+|ERP\d+|ERR\d+|DRP\d+|DRR\d+|SAM[A-Z]\d+|PXD\d+|MSV\d+|URS[0-9A-F]{10}|PF\d{5}|IPR\d{6}|ds\d{6}|PMC\d{6,}|[A-Z]{2}\d{6}\.\d+|[A-Z]{3}\d{5,}\.\d+)\b",
                text,
            )
        )
    )
    data_dois = sorted(
        set(
            unquote(d).rstrip(".,;:")
            for d in re.findall(r"doi:(10\.\d{4,9}/[^\s)\],;]+)", text, re.IGNORECASE)
        )
    )
    all_accs = list(dict.fromkeys([*uniprots, *ensembls, *pdbs, *repo_accs, *data_dois]))[:25]
    return all_accs, uniprots, ensembls, [p.upper() for p in pdbs]


def _extract_targets(
    slug: str,
    title: str,
    card_short: str,
    summary_md: str,
    uniprots: list[str],
    ensembls: list[str],
    pdbs: list[str],
    data_accs: list[str],
    is_human: bool,
) -> list[TargetEntity]:
    if slug in CURATED_TARGET_OVERRIDES:
        return [TargetEntity.model_validate(item) for item in CURATED_TARGET_OVERRIDES[slug]]

    candidates: list[str] = []
    # 1. Explicit italicized gene symbols (e.g., *LINC03112*, *ebgA*, *XRN1*, *dhrsx*)
    for m in re.finditer(r"\*([A-Za-z][A-Za-z0-9-]{2,14})\*", f"{title} {summary_md[:600]}"):
        tok = m.group(1)
        is_gene_like = (
            (tok.isupper() and len(tok) >= 3)
            or any(ch.isdigit() for ch in tok)
            or (tok[0].islower() and any(ch.isupper() for ch in tok[1:]))
        )
        if " " not in tok and tok.upper() not in NON_GENE_TOKENS and is_gene_like:
            candidates.append(tok)

    # 2. Uppercase/alphanumeric gene/protein symbols in title (e.g., HSP70, RNASEL, Cas9, PolB)
    clean_title = _strip_md(title)
    for m in re.finditer(r"\b([A-Z][A-Z0-9]{2,11}|[A-Z][a-z]{1,4}\d+[A-Za-z0-9]*)\b", clean_title):
        tok = m.group(1)
        if tok.upper() not in NON_GENE_TOKENS and not tok.isdigit():
            candidates.append(tok)

    dedup_symbols: list[str] = []
    seen_low: set[str] = set()
    for sym in candidates:
        if sym.lower() not in seen_low:
            seen_low.add(sym.lower())
            dedup_symbols.append(sym)

    genbank_ref = next((a for a in data_accs if a.startswith(("NC_", "NP_", "XP_", "WP_", "GCF_"))), None)

    targets: list[TargetEntity] = []
    if dedup_symbols:
        for idx, sym in enumerate(dedup_symbols[:2]):
            targets.append(
                TargetEntity(
                    gene_symbol=sym,
                    protein_name=card_short if idx == 0 else sym,
                    uniprot_accession=uniprots[idx] if idx < len(uniprots) else None,
                    ensembl_id=ensembls[idx] if idx < len(ensembls) else None,
                    genbank_or_refseq=genbank_ref if idx == 0 else None,
                    pdb_ids=pdbs[:4] if idx == 0 else [],
                    is_primary=(idx == 0),
                )
            )
    else:
        targets.append(
            TargetEntity(
                gene_symbol=None,
                protein_name=card_short or clean_title[:80],
                uniprot_accession=uniprots[0] if uniprots else None,
                ensembl_id=ensembls[0] if ensembls else None,
                genbank_or_refseq=genbank_ref,
                pdb_ids=pdbs[:4],
                is_primary=True,
            )
        )
    return targets


def _extract_keywords(topics: list[str], card_short: str, title: str) -> tuple[list[str], list[str]]:
    generic_low = {g.lower() for g in GENERIC_TOPICS}
    specific_topics = [
        t for t in topics if t.lower() not in generic_low and 5 <= len(t) <= 50
    ]
    clean_short = _strip_md(card_short)
    keywords: list[str] = []
    if clean_short:
        keywords.append(clean_short)
    for t in specific_topics[:5]:
        if t not in keywords:
            keywords.append(t)
    if not keywords:
        keywords.append(_strip_md(title)[:60])

    # High-precision mechanistic terms only (prefer multi-word or highly specific phrases)
    prior_terms: list[str] = []
    if clean_short and len(clean_short.split()) >= 2:
        prior_terms.append(clean_short)
    for t in specific_topics:
        if (len(t.split()) >= 2 or len(t) >= 10) and t not in prior_terms:
            prior_terms.append(t)
        if len(prior_terms) >= 3:
            break
    if not prior_terms:
        prior_terms = keywords[:2]
    return keywords[:6], prior_terms[:3]


def parse_catalog_page(
    index_entry: dict[str, Any],
    page_json: dict[str, Any],
    section_map: dict[str, tuple[int, str]],
    catalog_order: int = 0,
) -> ConjectureInput:
    """Convert an official Anthropic index entry + page.json into a validated ConjectureInput."""
    slug = str(index_entry["id"])
    conj_id = f"CONJ-{int(slug):03d}" if slug.isdigit() else f"CONJ-{slug}"

    sec_id = str(index_entry.get("section") or "")
    sec_order, sec_title = section_map.get(sec_id, (0, sec_id or "General"))
    roman = ROMAN_CHAPTERS.get(sec_order, str(sec_order) if sec_order else "?")
    chapter = f"Catalog I > Chapter {roman}: {sec_title}"

    body = page_json.get("body") or {}
    blocks: list[dict[str, Any]] = body.get("blocks") or []
    raw_title = str(body.get("title") or index_entry.get("title") or f"Conjecture {slug}")
    clean_title = _strip_md(raw_title)

    topics = list(dict.fromkeys([*(index_entry.get("topics") or []), *(body.get("topics") or [])]))
    card = body.get("card") or index_entry.get("card") or {}
    card_short = str(card.get("short") or "")
    card_text = str(card.get("text") or "")

    organism, organism_group, is_human, tax_id = _infer_organism_and_group(
        topics, raw_title, card_text
    )
    mechanism_cat = _infer_mechanism_category(sec_id, topics, clean_title)

    # Blocks by label
    outcome_md = "\n".join(str(b.get("markdown") or "") for b in blocks if b.get("label") == "outcome")
    sig_md = "\n".join(str(b.get("markdown") or "") for b in blocks if b.get("label") == "significance")
    sum_md = "\n".join(str(b.get("markdown") or "") for b in blocks if b.get("label") == "summary")
    ev_blocks = [str(b.get("markdown") or "") for b in blocks if b.get("label") == "evidence"]
    val_blocks = [str(b.get("markdown") or "") for b in blocks if b.get("label") == "validation"]
    refs_md = "\n".join(str(b.get("markdown") or "") for b in blocks if b.get("label") == "references")
    disc_md = "\n".join(str(b.get("markdown") or "") for b in blocks if b.get("label") == "disclosure")

    # Validation status
    status_raw = str(page_json.get("status") or index_entry.get("status") or "conjecture").lower()
    outcome_lower = outcome_md.lower()
    if status_raw == "finding" or "experimentally supported" in outcome_lower:
        val_status = AnthropicValidationStatus.PRELIMINARY_WETLAB
    elif "being tested" in outcome_lower or "under investigation" in outcome_lower or "in progress" in outcome_lower:
        val_status = AnthropicValidationStatus.UNDER_INVESTIGATION
    else:
        val_status = AnthropicValidationStatus.COMPUTATIONAL_ONLY

    val_summary = _strip_md(f"{outcome_md} {' '.join(val_blocks)}")[:700] if (outcome_md or val_blocks) else None

    summary_hypothesis = _strip_md(sig_md or card_text or clean_title)[:900]
    if len(summary_hypothesis) < 10:
        summary_hypothesis = clean_title
    proposed_mechanism = _strip_md(sum_md or card_text or sig_md or clean_title)[:1000]
    if len(proposed_mechanism) < 10:
        proposed_mechanism = summary_hypothesis

    bio_evidence: list[str] = []
    for ev in ev_blocks[:5]:
        first_para = ev.split("\n\n")[0]
        cleaned = _strip_md(first_para)
        if cleaned:
            bio_evidence.append(cleaned[:450])
    if not bio_evidence:
        bio_evidence.append(_strip_md(card_text or summary_hypothesis)[:450])

    limitations = _extract_limitations(blocks)
    cited_refs = _parse_references_block(refs_md) if refs_md else []
    data_accs, uniprots, ensembls, pdbs = _extract_data_accessions(blocks)
    targets = _extract_targets(
        slug=slug,
        title=raw_title,
        card_short=card_short,
        summary_md=f"{sig_md} {sum_md}",
        uniprots=uniprots,
        ensembls=ensembls,
        pdbs=pdbs,
        data_accs=data_accs,
        is_human=is_human,
    )
    search_keywords, prior_art_terms = _extract_keywords(topics, card_short, clean_title)

    released_at = str(page_json.get("released_at") or index_entry.get("first_released_at") or "")
    version_date = released_at[:10] if len(released_at) >= 10 else None

    return ConjectureInput(
        conjecture_id=conj_id,
        catalog_slug=slug,
        catalog_order=catalog_order,
        chapter_number=sec_order,
        catalog_chapter=chapter,
        catalog_version_date=version_date,
        catalog_url=f"{CATALOG_BASE_URL}/genome-gazing/{slug}",
        title=clean_title,
        organism=organism,
        organism_group=organism_group,
        taxonomy_id=tax_id,
        is_human=is_human,
        topics=topics[:8],
        mechanism_category=mechanism_cat,
        patent_disclosure=_strip_md(disc_md) if disc_md.strip() else None,
        summary_hypothesis=summary_hypothesis,
        proposed_mechanism=proposed_mechanism,
        bioinformatic_evidence=bio_evidence,
        anthropic_validation_status=val_status,
        anthropic_validation_summary=val_summary or None,
        limitations_noted_by_anthropic=limitations,
        targets=targets,
        data_accessions=data_accs,
        cited_references=cited_refs,
        search_keywords=search_keywords,
        prior_art_query_terms=prior_art_terms,
    )


def fetch_full_catalog(
    output_dir: Path,
    settings: AuditorSettings | None = None,
    max_workers: int = 12,
    clean_existing: bool = True,
) -> CatalogFetchSummary:
    """Download all 270 official conjectures from conjectures.claude.com and save validated JSON cards."""
    cfg = settings or AuditorSettings()
    output_dir.mkdir(parents=True, exist_ok=True)

    with httpx.Client(
        timeout=cfg.http_timeout_seconds,
        headers={"User-Agent": cfg.user_agent},
        follow_redirects=True,
    ) as client:
        index_resp = client.get(INDEX_JSON_URL)
        index_resp.raise_for_status()
        index_data = index_resp.json()

        section_map: dict[str, tuple[int, str]] = {}
        for col in index_data.get("collections") or []:
            for sec in (col.get("body") or {}).get("sections") or []:
                section_map[str(sec["id"])] = (int(sec.get("order", 0)), str(sec.get("title", "")))

        entries: list[dict[str, Any]] = index_data.get("conjectures") or []

        # Compute official catalog order: sorted by chapter order (1..8) preserving within-chapter index order
        indexed_entries = list(enumerate(entries))
        indexed_entries.sort(
            key=lambda pair: (
                section_map.get(str(pair[1].get("section") or ""), (99, ""))[0],
                pair[0],
            )
        )
        order_by_slug = {
            str(entry["id"]): rank for rank, (_, entry) in enumerate(indexed_entries, start=1)
        }

        if clean_existing:
            for old_file in output_dir.glob("*.json"):
                old_file.unlink()

        def _fetch_one(entry: dict[str, Any]) -> tuple[str, ConjectureInput | None, str | None]:
            slug = str(entry["id"])
            versions = entry.get("versions") or []
            if not versions:
                return slug, None, "No versions array"
            rel_path = versions[-1]["path"]
            url = f"{CATALOG_BASE_URL}/data/{rel_path}"
            try:
                resp = client.get(url)
                resp.raise_for_status()
                conj = parse_catalog_page(
                    entry,
                    resp.json(),
                    section_map,
                    catalog_order=order_by_slug.get(slug, 0),
                )
                return slug, conj, None
            except Exception as exc:
                return slug, None, str(exc)

        written = 0
        failed: list[str] = []
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = [pool.submit(_fetch_one, entry) for entry in entries]
            for fut in as_completed(futures):
                slug, conj, err = fut.result()
                if conj is None or err is not None:
                    failed.append(f"{slug}: {err}")
                    continue
                fname = f"conj_{int(slug):03d}.json" if slug.isdigit() else f"conj_{slug}.json"
                out_file = output_dir / fname
                out_file.write_text(
                    json.dumps(conj.model_dump(mode="json"), indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
                written += 1

    return CatalogFetchSummary(
        total_in_index=len(entries),
        written_files=written,
        failed_slugs=failed,
        output_dir=output_dir,
    )
