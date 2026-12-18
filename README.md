# Claude Conjectures Auditor

> **Language:** **English** | [Español (`README.es.md`)](README.es.md)

**Reproducible, traceable scientific verification pipeline for Anthropic's [Claude Conjectures](https://conjectures.claude.com/) catalog (*Catalog I: Genome Gazing*, 270 AI-generated biological hypotheses).**

In its release of the 270 biological conjectures (*"Scaling agentic discovery reveals anomalous biological phenomena"*), Anthropic openly acknowledged that some AI-generated hypotheses will turn out to be false, others may already be described in the scientific literature, and AI agents can sometimes take cited studies too literally. **Claude Conjectures Auditor** addresses this exact gap: it verifies whether an AI-generated biological claim has real, reproducible support across authoritative scientific registries—and emits print-ready **R&D / Regulatory Affairs Preliminary Audit Dossiers** where every claim can be audited by a human reviewer in seconds.

---

## MVP Audit Results (4 Real Conjectures from `conjectures.claude.com`)

The MVP ships with **4 authentic conjecture cards** extracted verbatim from Anthropic's official catalog, audited end-to-end against live **PubMed (`Bio.Entrez`)**, **Europe PMC (incl. bioRxiv preprints)**, **Crossref**, **UniProtKB**, **NCBI Gene**, and **ClinVar**:

| Dossier ID | Catalog # | Biological Hypothesis | Organism | Anthropic Status | Citations Verified | Score | Traffic Light | HTML Dossier |
| :--- | :---: | :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| `CONJ-032-EBG` | [#32](https://conjectures.claude.com/genome-gazing/32) | Natural substrate of *E. coli* Ebg beta-galactosidase is collagen galactosyl-hydroxylysine | *E. coli* K-12 MG1655 | Preliminary wet-lab | 9/9 DOIs (+1 thesis URL) | **87.4 / 100** | 🟢 **GREEN** | [Open Dossier](reports/dossiers/conj-032-ebg.html) |
| `CONJ-031-FRIDGE` | [#31](https://conjectures.claude.com/genome-gazing/31) | Phage RuvC nuclease family (FRIDGE) using dual 5-nt RNA guides to cut 8-bp dsDNA | Bacteriophages (*PauloDiaboli*) | Preliminary wet-lab | 9/9 DOIs | **89.8 / 100** | 🟢 **GREEN** | [Open Dossier](reports/dossiers/conj-031-fridge.html) |
| `CONJ-025-LINC03112` | [#25](https://conjectures.claude.com/genome-gazing/25) | Human brain lncRNA `LINC03112` encodes a conserved 42-aa transmembrane microprotein | *Homo sapiens* | In silico only | 10/10 DOIs | **89.8 / 100** | 🟡 **YELLOW** | [Open Dossier](reports/dossiers/conj-025-linc03112.html) |
| `CONJ-026-RNASEL` | [#26](https://conjectures.claude.com/genome-gazing/26) | Human cells religate & translate mRNAs cleaved by antiviral RNase L (lupus / HBV link) | *Homo sapiens* | In silico only | 10/10 (DOIs + PMCIDs) | **84.0 / 100** | 🟡 **YELLOW** | [Open Dossier](reports/dossiers/conj-026-rnasel.html) |

> Browse the interactive summary dashboard (filterable by traffic light, organism group, and search query): **[`reports/index.html`](reports/index.html)**.

---

## Architecture (4-Stage Pipeline: Built for 4 → 270 Scale)

```mermaid
flowchart TD
    A["Anthropic Catalog Cards (data/conjectures/*.json)"] --> B["Stage 1: Ingest & Pydantic v2 Validation (+ SHA-256)"]
    B --> C[("SQLite Audit Store (data/audit.db)")]
    C --> D["Stage 2: Verification Orchestrator (SQLite HTTP Cache + Rate Limiter)"]
    D --> D1["PubMed / Bio.Entrez (Citations + Prior Art)"]
    D --> D2["Europe PMC + Crossref (Preprints, DOIs, PMCIDs, Retractions)"]
    D --> D3["UniProtKB + NCBI Gene (Existence, Reviewed Status, Domains, AlphaFold)"]
    D --> D4["ClinVar / Bio.Entrez (Human Pathogenic Variants)"]
    D1 & D2 & D3 & D4 --> C
    C --> E["Stage 3: Deterministic Evidence Index (0-100) + Regulatory Traffic Light"]
    E --> C
    C --> F["Stage 4: Jinja2 Print-Ready HTML Dossiers + Portfolio Dashboard"]
```

### Key Design Highlights
- **Git-Friendly Canonical Input → Versioned SQLite Store:** Conjecture cards live as strictly validated Pydantic v2 JSON files (`data/conjectures/*.json`) hashed with `SHA-256` and ingested idempotently into normalized SQLite tables (`conjectures`, `audit_runs`, `citations_checked`, `literature_hits`, `protein_gene_records`, `clinical_summaries`, `audit_scores`). Re-running audits months later creates a versioned historical trail.
- **Zero-LLM-Cost Deterministic Verification:** Every single check runs deterministically against authoritative public APIs with exact query strings logged in every dossier.
- **Citation Integrity & Retraction Detection:** Resolves PMIDs, DOIs, and PMCIDs across Crossref, Europe PMC, and PubMed, computes lexical alignment between the claimed finding and resolved title/abstract, and triggers hard flags on fabricated identifiers or **retracted publications**.
- **Independent Literature Scan (incl. Preprints):** Queries both PubMed and Europe PMC (`bioRxiv`/`medRxiv`) while excluding citations already listed by Anthropic, classifying independent hits for potential contradictions or duplicate prior art.
- **Persistent Local Cache & Polite Rate Limiting:** `.cache/api_cache.db` (configurable TTL) + per-host rate limiter keeps NCBI E-utilities compliant (`2.5 req/s` default, `8 req/s` with free `NCBI_API_KEY`). Re-auditing all 4 conjectures from cache completes in **~1.2 seconds**.
- **Offline, Print-Ready Regulatory Dossiers:** Standalone Jinja2 HTML reports (zero external CDN dependencies, `@media print` CSS for PDF export) linking directly to every PMID, DOI, UniProt accession, AlphaFoldDB entry, NCBI Gene ID, and ClinVar query.

---

## Evidence & Traceability Index + Regulatory Traffic Light

Each conjecture receives a transparent **0–100 score** across five weighted dimensions (with adaptive weight redistribution so non-human microbial/phage conjectures are never penalized for lacking human ClinVar records):

| Dimension | Human Weight | Non-Human Weight | Audit Focus |
| :--- | :---: | :---: | :--- |
| **1. Citation Traceability & Integrity** | 25% | 25% | Official resolution of PMIDs/DOIs/PMCIDs, claim-title/abstract alignment, zero retractions |
| **2. Database Grounding & Novelty Gap** | 25% | 30% | Verification in UniProtKB & NCBI Gene; confirms uncharacterized/open functional gap |
| **3. Literature Novelty (Prior Art & Refutation)** | 25% | 30% | Independent PubMed + Europe PMC/bioRxiv scan for refutation or duplicate discovery |
| **4. Human Clinical Relevance (ClinVar)** | 15% | *N/A (0%)* | Pathogenic / likely pathogenic variants and clinical submissions for human loci |
| **5. Experimental Maturity** | 10% | 15% | Distinguishes computational-only predictions from preliminary wet-lab supported claims |

### Traffic Light Classification Rules
- 🟢 **GREEN (High Traceability & Strong Novelty Signal):** Score ≥ 75, zero hard flags, verified citations, grounded database gap, and no direct contradiction or duplicate prior art.
- 🟡 **YELLOW (Expert Review Required):** Score 45–74, **or** any yellow caution flag (e.g., purely *in silico* computational hypothesis without wet-lab proof yet, partial prior-art overlap, or single unresolved citation).
- 🔴 **RED (Contradiction, Prior Art, or Traceability Alert):** Score < 45, **or** any hard flag: retracted citation, hallucinated/unresolved citations, direct literature contradiction, strong duplicate prior art, or ungrounded biological entity.

---

## Quickstart

### 1. Installation
```bash
git clone <your-repo-url>
cd claude-conjectures-auditor

python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -e ".[dev]"
```

*(Optional)* Copy `.env.example` to `.env` and add your email and a free `NCBI_API_KEY` (recommended before scaling to all 270 conjectures):
```bash
cp .env.example .env
```

### 2. Run the Full 4-Stage Pipeline
```bash
# Run everything end-to-end (ingest -> live API audit -> HTML dossiers)
cca run-all

# Or execute step by step:
cca ingest data/conjectures
cca audit                     # Add --id CONJ-032-EBG for a single card, or --no-cache to refresh
cca report --out reports
```

Open `reports/index.html` in any browser to explore the portfolio dashboard and individual dossiers.

### 3. Run Offline Unit Tests & Linter
All automated tests run 100% offline using `pytest` and `respx` HTTP mocks:
```bash
pytest
ruff check src tests
```

---

## Repository Structure

```text
claude-conjectures-auditor/
├── data/
│   ├── conjectures/                # Canonical Pydantic-validated JSON cards (4 MVP -> 270 scale)
│   └── audit.db                    # Normalized SQLite audit database
├── reports/
│   ├── index.html                  # Filterable portfolio dashboard
│   └── dossiers/                   # Print-ready HTML dossiers (4 MVP reports included)
├── src/conjectures_auditor/
│   ├── cli.py                      # Typer CLI (`cca` / `conjectures-auditor`)
│   ├── config.py                   # Pydantic-settings environment config
│   ├── models/                     # Pydantic v2 input & evidence schemas
│   ├── db/                         # SQLite repository & versioned run hydration
│   ├── clients/                    # Cached & rate-limited PubMed/Gene/ClinVar, Europe PMC, UniProt, Crossref
│   ├── pipeline/                   # Ingester, Verifier, Deterministic Scorer, Wet-Lab Advisor
│   └── reporting/                  # Jinja2 generator & standalone HTML/CSS templates
├── tests/                          # Offline pytest suite (models, DB, clients, scorer, reporting)
├── README.md                       # English documentation
├── README.es.md                    # Documentación en Español
└── pyproject.toml
```

---

## Scaling from 4 to All 270 Conjectures

The codebase is architected to scale directly to the full catalog without structural refactoring:
1. **Batch Catalog Import:** Anthropic's catalog index (`https://conjectures.claude.com/data/index.json` + individual `/genome-gazing/{slug}` pages) maps directly onto `ConjectureInput` fields (`catalog_slug`, `catalog_chapter`, `organism_group`, `topics`, `targets`, `cited_references`). Drop all 270 JSON cards into `data/conjectures/` and run `cca run-all`.
2. **High-Throughput Polite Execution:** Add a free `NCBI_API_KEY` in `.env` (raises Entrez rate limit to 10 req/s) and rely on `.cache/api_cache.db` for incremental resumes if interrupted.
3. **Optional Semantic Review Hook:** The deterministic scoring rubric can be extended with an optional abstract-reading LLM reviewer strictly as an *advisory annotation layer* on top of verified database records.

---

## License

MIT License — see [LICENSE](LICENSE).
