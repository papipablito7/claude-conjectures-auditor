# Claude Conjectures Auditor

> **Language:** **English** | [Español (`README.es.md`)](README.es.md)

**Reproducible, traceable scientific verification pipeline covering all 270 biological hypotheses in Anthropic's [Claude Conjectures](https://conjectures.claude.com/) catalog (*Catalog I: Genome Gazing*, December 2026).**

In its release of the 270 biological conjectures (*"Scaling agentic discovery reveals anomalous biological phenomena"*), Anthropic openly acknowledged that some AI-generated hypotheses will turn out to be false, others may already be described in the scientific literature, and AI agents can sometimes take cited studies too literally. **Claude Conjectures Auditor** addresses this exact problem at full catalog scale: it downloads, validates, and audits every conjecture deterministically against authoritative primary databases—and generates **270 print-ready R&D / Regulatory Affairs HTML Audit Dossiers** plus a filterable **Portfolio Dashboard (`reports/index.html`)**.

---

## Full-Catalog Live Audit Results (270 / 270 Conjectures)

All **270 official conjectures** were downloaded directly from `https://conjectures.claude.com/data/index.json` (and individual `page.json` records) and audited live against **PubMed (`Bio.Entrez`)**, **Europe PMC (batch lookup + preprints)**, **Crossref**, **UniProtKB**, **NCBI Gene**, and **ClinVar**:

| Metric | Full-Catalog Result |
| :--- | :--- |
| **Conjectures Audited** | **270 / 270** (100% of *Catalog I: Genome Gazing*, across all 8 chapters & 10 organism groups) |
| **Average Evidence & Traceability Score** | **83.7 / 100** |
| **🟢 GREEN — High Traceability & Strong Novelty** | **22** (8.1%) — includes all 4 Anthropic preliminary wet-lab findings + 18 actively tested hypotheses |
| **🟡 YELLOW — Expert Review (In Silico / Partial)** | **243** (90.0%) — traceable computational hypotheses awaiting wet-lab confirmation |
| **🔴 RED — Prior Art or Grounding Alert** | **5** (1.9%) — 1 strong prior-art overlap (`CONJ-287`) + 4 ungrounded/biophysical entries lacking standard DB accessions |
| **Declared Citations Audited** | **3,686 total** — **3,631 / 3,644 (99.6%)** machine-resolvable DOIs/PMCIDs/PMIDs verified; **0 retracted**; 13 single unresolved flags; 42 external non-DOI sources |
| **Independent Literature Hits Scanned** | **594** un-cited PubMed/Europe PMC hits (`4` prior-art overlap signals, `97` supporting context, `493` background) |

> **Explore the full interactive 270-conjecture dashboard** (filter by Traffic Light, Organism, Chapter, Anthropic Validation Status, search, sort, and one-click CSV export): **[`reports/index.html`](reports/index.html)**.  
> **Read the full publishable audit findings & forensic red-flag analysis (Spanish):** **[`INFORME_AUDITORIA_270.md`](INFORME_AUDITORIA_270.md)**.

### Featured Dossiers (Highlights Across Green, Yellow & Red)

| Dossier ID | Catalog # | Biological Hypothesis | Organism | Status | Score | Traffic Light | HTML Dossier |
| :--- | :---: | :--- | :--- | :--- | :---: | :---: | :--- |
| `CONJ-033` | [#33](https://conjectures.claude.com/genome-gazing/33) | Stony corals encode catalytically active homologs of bacterial restriction enzyme Eco29kI | Invertebrates | Preliminary wet-lab | **94.3 / 100** | 🟢 **GREEN** | [Open Dossier](reports/dossiers/conj-033.html) |
| `CONJ-031` | [#31](https://conjectures.claude.com/genome-gazing/31) | FRIDGE phage RuvC nucleases using dual 5-nt RNA guides to cut 8-bp dsDNA | Phages | Preliminary wet-lab | **89.8 / 100** | 🟢 **GREEN** | [Open Dossier](reports/dossiers/conj-031.html) |
| `CONJ-034` | [#34](https://conjectures.claude.com/genome-gazing/34) | Animal genomes contain self-splicing inteins moving between DNA polymerases | Invertebrates | Preliminary wet-lab | **89.8 / 100** | 🟢 **GREEN** | [Open Dossier](reports/dossiers/conj-034.html) |
| `CONJ-032` | [#32](https://conjectures.claude.com/genome-gazing/32) | Natural substrate of *E. coli* Ebg β-galactosidase is collagen Gal-Hyl | *E. coli* K-12 | Preliminary wet-lab | **87.4 / 100** | 🟢 **GREEN** | [Open Dossier](reports/dossiers/conj-032.html) |
| `CONJ-025` | [#25](https://conjectures.claude.com/genome-gazing/25) | Human brain lncRNA `LINC03112` encodes a conserved 42-aa transmembrane peptide | *Homo sapiens* | In silico only | **89.8 / 100** | 🟡 **YELLOW** | [Open Dossier](reports/dossiers/conj-025.html) |
| `CONJ-026` | [#26](https://conjectures.claude.com/genome-gazing/26) | Human cells religate & translate mRNAs cleaved by antiviral RNase L (lupus/HBV) | *Homo sapiens* | In silico only | **84.0 / 100** | 🟡 **YELLOW** | [Open Dossier](reports/dossiers/conj-026.html) |
| `CONJ-287` | [#287](https://conjectures.claude.com/genome-gazing/287) | Unusually long bacterial CRISPR repeats (`PRIOR_ART_DUPLICATION` alert) | Bacteria | In silico only | **64.8 / 100** | 🔴 **RED** | [Open Dossier](reports/dossiers/conj-287.html) |

---

## Architecture (Full 270-Conjecture Pipeline)

```mermaid
flowchart TD
    A["conjectures.claude.com (/data/index.json + 270 page.json)"] --> B["cca fetch-catalog -> 270 JSON Cards (data/conjectures/)"]
    B --> C["Stage 1: Ingest & Pydantic v2 Validation (+ SHA-256)"]
    C --> D[("SQLite WAL Audit Store (data/audit.db)")]
    D --> E["Stage 2: Concurrent Verifier (6 Workers + SQLite Cache + Rate Limiter)"]
    E --> E1["Europe PMC Batch Lookup + Preprints (DOIs, PMCIDs, PMIDs)"]
    E --> E2["PubMed / Bio.Entrez + Crossref Fallback (Prior Art + Retractions)"]
    E --> E3["UniProtKB + NCBI Gene (Existence, Reviewed Status, Domains, AlphaFold)"]
    E --> E4["ClinVar / Bio.Entrez (Human Pathogenic Variants)"]
    E1 & E2 & E3 & E4 --> D
    D --> F["Stage 3: Deterministic Evidence Index (0-100) + Regulatory Traffic Light"]
    F --> D
    D --> G["Stage 4: Jinja2 270 Print-Ready HTML Dossiers + Filterable index.html"]
```

### Key Engineering Highlights
- **Official Catalog Importer (`cca fetch-catalog`):** Fetches and parses all 270 official `page.json` records directly from `conjectures.claude.com`, extracting hypotheses, mechanisms, bioinformatic evidence, limitations, primary repository accessions (`RefSeq`/`GenBank`/`SRA`/`GEO`/`BioProject`/`PRIDE`/`Ensembl`/`PDB`), and all 3,686 references with URL-decoded DOIs/PMCIDs/PMIDs.
- **High-Throughput Polite Execution:** Uses **Europe PMC batch queries** (resolving up to 12 DOIs/PMCIDs/PMIDs per HTTP request), a thread-safe SQLite response cache (`.cache/api_cache.db`), per-host rate limiting, SQLite WAL mode, and incremental `--resume` checkpointing by `SHA-256`. Auditing all 270 conjectures live completes in **~5 minutes** (and re-audits from cache in seconds).
- **Zero-LLM-Cost Deterministic Verification:** Every score, rule check, and traffic-light decision is 100% deterministic, reproducible, and auditable with exact API query strings logged inside every dossier.
- **Offline, Print-Ready Regulatory Dossiers + CSV Export:** All 270 standalone HTML dossiers and the interactive `reports/index.html` work completely offline with zero external CDN dependencies and `@media print` CSS for PDF export.

---

## Evidence & Traceability Index + Regulatory Traffic Light

Each conjecture receives a transparent **0–100 score** across five weighted dimensions (with adaptive weights for human vs. non-human organisms):

| Dimension | Human Weight | Non-Human Weight | Audit Focus |
| :--- | :---: | :---: | :--- |
| **1. Citation Traceability & Integrity** | 25% | 25% | Official resolution of PMIDs/DOIs/PMCIDs, claim-title/abstract alignment, zero retractions |
| **2. Database Grounding & Novelty Gap** | 25% | 30% | Verification in UniProtKB, NCBI Gene, or primary repository accessions (`RefSeq`/`SRA`/`PDB`/`Ensembl`) |
| **3. Literature Novelty (Prior Art & Refutation)** | 25% | 30% | Independent PubMed + Europe PMC scan excluding already-cited references |
| **4. Human Clinical Relevance (ClinVar)** | 15% | *N/A (0%)* | Pathogenic / likely pathogenic ClinVar variants for human loci (12 human conjectures) |
| **5. Experimental Maturity** | 10% | 15% | Distinguishes computational-only predictions from actively tested / preliminary wet-lab supported claims |

### Traffic Light Rules
- 🟢 **GREEN:** Score ≥ 75, zero hard/caution flags, verified citations, grounded database gap, and no refutation or duplicate prior art.
- 🟡 **YELLOW:** Score 45–74 **or** any yellow caution flag (e.g., purely *in silico* computational hypothesis awaiting wet-lab proof, single unresolved citation, or partial prior-art overlap).
- 🔴 **RED:** Score < 45 **or** any hard flag: retracted citation, 2+ unresolved/fabricated citations, direct literature contradiction, strong prior-art duplication (`>=2` independent overlapping papers), or completely ungrounded target entity.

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

*(Optional)* Copy `.env.example` to `.env` to configure your `NCBI_EMAIL` and an optional free `NCBI_API_KEY` (boosts NCBI Entrez throughput from 2.5 to 8 req/s).

### 2. Run the Full 270-Conjecture Pipeline
```bash
# Run everything end-to-end (download 270 cards -> ingest -> concurrent live audit -> 270 HTML dossiers)
cca run-all --fetch --workers 6

# Or step by step:
cca fetch-catalog                                # Downloads all 270 cards into data/conjectures/
cca ingest data/conjectures                      # Validates with Pydantic v2 & upserts into SQLite
cca audit --workers 6 --resume                   # Audits pending/changed cards with live progress bar
cca audit --id CONJ-032 --no-cache               # Refresh a single conjecture live
cca report --out reports                         # Generates reports/index.html + 270 HTML dossiers
```

Open `reports/index.html` in any browser to filter, sort, export CSV, or inspect any of the 270 dossiers.

### 3. Run Offline Unit Tests & Linter
```bash
pytest
ruff check src tests
```

---

## Repository Structure

```text
claude-conjectures-auditor/
├── data/
│   ├── conjectures/                # All 270 validated JSON conjecture cards (conj_001.json .. conj_313.json)
│   └── audit.db                    # Normalized SQLite audit database (all 270 completed audit runs)
├── reports/
│   ├── index.html                  # Interactive 270-conjecture portfolio dashboard + CSV export
│   └── dossiers/                   # 270 print-ready HTML dossiers
├── src/conjectures_auditor/
│   ├── cli.py                      # Typer CLI (`cca fetch-catalog`, `ingest`, `audit`, `report`, `run-all`)
│   ├── config.py                   # Pydantic-settings environment configuration
│   ├── models/                     # Pydantic v2 input & audit evidence schemas
│   ├── db/                         # SQLite WAL repository & resumable run tracking
│   ├── clients/                    # Thread-safe cached & rate-limited NCBI, Europe PMC, UniProt, Crossref clients
│   ├── pipeline/                   # Catalog Importer, Ingester, Batch Verifier, Scorer, Wet-Lab Advisor
│   └── reporting/                  # Jinja2 generator & standalone HTML/CSS templates
├── tests/                          # Offline pytest suite (models, DB, clients, scorer, reporting)
├── README.md                       # English documentation
├── README.es.md                    # Documentación en Español
└── pyproject.toml
```

---

## License

MIT License — see [LICENSE](LICENSE).
