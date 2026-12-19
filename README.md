# Claude Conjectures Auditor

> **Language:** **English** | [Español (`README.es.md`)](README.es.md)  
> **Live Interactive Dashboard (GitHub Pages):** **[https://papipablito7.github.io/claude-conjectures-auditor/](https://papipablito7.github.io/claude-conjectures-auditor/)**

**100% deterministic, primary-registry scientific audit pipeline covering all 270 biological hypotheses in Anthropic's [Claude Conjectures](https://conjectures.claude.com/) catalog (*Catalog I: Genome Gazing*, December 2026).**

In its release of the 270 biological conjectures (*"Scaling agentic discovery reveals anomalous biological phenomena"*), Anthropic openly acknowledged that some AI-generated hypotheses will turn out to be false, others may already be described in the literature, and AI agents can take prior studies too literally. **Claude Conjectures Auditor** verifies every single conjecture **exclusively against authoritative, persistent primary scientific registries** (**PubMed, Europe PMC, Crossref, DataCite, OpenAlex, UniProtKB, NCBI Gene, and ClinVar** — zero ephemeral social media scraping, zero LLM scoring cost) so any researcher who clones this repository gets reproducible, line-by-line auditable results.

---

## Full-Catalog Calibrated Audit Results (v0.2.0 — 270 / 270 Conjectures)

| Metric | Verified V0.2 Result (Primary Registries Only) |
| :--- | :--- |
| **Conjectures Audited** | **270 / 270** (100% of *Catalog I: Genome Gazing*, Chapters I–VIII in official order `1..270`) |
| **Average Evidence & Traceability Score** | **85.2 / 100** |
| **🟢 GREEN — Verified / High Traceability** | **20** (7.4%) — all 4 Anthropic preliminary wet-lab findings + 16 actively tested hypotheses with clean controls |
| **🟡 AMBER — Manual Review Required** | **250** (92.6%) — `248` computational-only (*in silico*), `11` internal stress-test caveats disclosed by Anthropic, `2` aggregate-only metagenomic datasets, `1` real published erratum (`CONJ-013`) |
| **🔴 RED — Confirmed Critical Alert** | **0** (0.0%) — **0 retracted papers**, **0 confirmed non-existent DOIs/PMIDs**, **0 direct contradictions** |
| **⚪ GRAY — Technical Verification Error** | **0** (0.0%) — **0 unresolved API timeouts or HTTP errors** |
| **Declared Citations Verified** | **3,650 / 3,650 (100.0%)** resolvable identifiers verified (`3,482` peer-reviewed + `167` preprints + `1` published erratum) across Europe PMC (`3,594`), Crossref (`39`), DataCite (`12`), and PubMed (`5`); plus `42` external non-DOI links |

> **Explore the interactive 270-conjecture web dashboard** (clickable 4-tier severity KPI cards, Humans vs. Organism pills, Official Catalog Order Ch. I→VIII, Hero Search bar, Cards/Table toggle, Back-button filter persistence, and CSV/JSON export): **[`reports/index.html`](reports/index.html)**.  
> **Read the full forensic calibration & audit report:** **[`AUDIT_REPORT_270.md`](AUDIT_REPORT_270.md)** (English) | **[`INFORME_AUDITORIA_270.md`](INFORME_AUDITORIA_270.md)** (Español).

---

## False-Positive Rate & Calibration (Transparency Note)

A zero-red-alert result (`0/270 RED`) is only credible if you prove you audited your own auditor. During our **first uncalibrated pass (v0.1)** across all 270 conjectures, the pipeline initially fired **5 RED alerts** and **13 unresolved DOI warnings**. Rather than reporting raw automated flags at face value, we manually inspected every single alert and ran an independent read-only **`ScientificDoubleChecker`** subagent. Every v0.1 RED alert proved to be an automated heuristic or API-coverage limitation—not a fabricated Anthropic citation:

| v0.1 Automated Alert | Affected Conjectures | Forensic Root Cause (Manual Inspection) | V0.2 Engineering Calibration |
| :--- | :---: | :--- | :--- |
| **40 false-positive DOI misses** *(caught mid-v0.1)* | 40 cards | Classic Elsevier DOIs contained URL-encoded parentheses (`%28`/`%29`), double-encoded before querying Crossref. | Added `urllib.parse.unquote()` normalization in importer, Crossref, DataCite & Europe PMC clients. |
| **11 unresolved DOI warnings** (`SINGLE_UNRESOLVED_CITATION`) | `CONJ-012`, `042` (+8 genetic-code cards), `305` | Valid doctoral-thesis (`10.3929/ethz-b-000706553`, `10.25560/130543`) and Dryad (`10.5061/dryad.6gr08`) DOIs registered in **DataCite**, not Crossref. | Added **`DataCiteClient`** + **`OpenAlexClient`** fallback cascade → **3,650/3,650 (100%)** resolved. |
| **2 unresolved journal DOIs** (`CONJ-001`, `CONJ-005`) | `CONJ-001`, `CONJ-005` | Valid *NAR* (`10.1093/nar/gkx661`) & *Nature Immunology* (`10.1038/ni920`) papers that hit transient batch timeouts. | Added exponential-backoff retries and separated **`GRAY — Technical Error`** from **`RED — Confirmed 404`**. |
| **2 false `UNGROUNDED_ENTITY` REDs** (`CONJ-233`, `CONJ-313`) | `CONJ-233`, `CONJ-313` | Anthropic **did** cite persistent primary anchors (`OpenNeuro ds005127`/`ds008792`, `PMC10892097`, `PMC3296691`, DOIs), missed by our v0.1 regex. | Expanded data-block accession extractor (`ds\d{6}`, `PMC\d+`, embedded `doi:...`). |
| **2 over-severe `UNGROUNDED_ENTITY` REDs** (`CONJ-137`, `CONJ-242`) | `CONJ-137`, `CONJ-242` | Data blocks describe aggregate metagenomic counts without listing per-genome IDs — a real reproducibility caveat, not a fabricated entity. | Reclassified aggregate-only datasets to **`AMBER` (`AGGREGATE_DATA_ONLY`)**. |
| **1 false `PRIOR_ART_DUPLICATION` RED** (`CONJ-287`) + 5 v0.2-draft AMBER overlaps | `CONJ-287` (and `038`, `166`, `228`, `235`, `293`) | Broad catalog tags (`"crispr"`, `"freshwater"`, `"gene loss"`, `"protein folds"`) matched unrelated papers (e.g., *Betta fish* gene editing, 2007 lattice study). | Filtered broad taxonomy/topic tags from mechanistic queries and classified automated lexical overlap as **`AMBER`** manual review (never automatic RED). |
| **Double-Check Subagent Audit (6 fixes)** | `CONJ-013`, `233`, `293`, UI | Independent `ScientificDoubleChecker` caught stale v0.1 Crossref cache metadata (unlocking a real published **erratum** on `CONJ-013`, `10.1039/c7ee00135e`), unstripped PubMed XML tags, latent NCBI timeout-as-404 risk, and triple UI render. | Fixed all 6 findings before release; `CONJ-293` rightly promoted to **GREEN (88.0)**; `CONJ-013` cleanly flagged **`AMBER · ERRATUM`**. |

**Takeaway:** Documenting how our false-positive rate dropped from **5/270 false REDs + 13/3,650 false DOI misses** to **0 false REDs and 100% registry verification** ensures every remaining flag (`AMBER` erratum, `AMBER` internal stress-test caveats, `AMBER` aggregate provenance, `AMBER` preprints) represents a genuine, human-auditable signal.

---

## 4-Tier Severity Model (Code & UI)

Instead of a single overloaded red flag, v0.2 separates severity cleanly across both Python models (`TrafficLight`) and the interactive HTML UI:

| Severity | Label | Exact Deterministic Criteria |
| :---: | :--- | :--- |
| 🟢 **`GREEN`** | **Verified / High Traceability** | Score ≥ 75, zero RED/GRAY/AMBER flags, 100% resolvable citations verified without retractions, persistent database anchors, and preliminary wet-lab or active testing underway. |
| 🟡 **`AMBER`** | **Manual Review Required** | Traceable in primary registries with zero confirmed red alerts, but requires expert review: computational-only (*in silico*), published **erratum/corrigendum** (e.g. `CONJ-013`), heavy preprint reliance, low lexical overlap, candidate literature overlap, aggregate metagenomic data (`CONJ-137`, `242`), or negative internal stress-test disclosed by Anthropic (11 conjectures). |
| 🔴 **`RED`** | **Confirmed Critical Alert** | Reserved strictly for objective, confirmed failures: **retracted publication** in official registries, **confirmed HTTP 404** identifier across ALL 5 registries (zero API errors), or high-specificity direct literature contradiction. |
| ⚪ **`GRAY`** | **Technical Verification Error** | Strictly separates infrastructure failures from scientific faults: API timeout, HTTP 429/5xx, or missing upstream metadata preventing deterministic lookup. |

---

## Architecture (Primary-Registry Deterministic Pipeline)

```mermaid
flowchart TD
    A["conjectures.claude.com (/data/index.json + 270 page.json)"] --> B["cca fetch-catalog -> 270 JSON Cards (Official Order 1..270)"]
    B --> C["Stage 1: Ingest & Pydantic v2 Validation (+ SHA-256)"]
    C --> D[("SQLite WAL Audit Store (data/audit.db)")]
    D --> E["Stage 2: Concurrent Verifier (6 Workers + Thread-Safe Cache + Backoff)"]
    E --> E1["Europe PMC Batch + Preprints + Errata"]
    E --> E2["Crossref + DataCite + OpenAlex Fallback Cascade"]
    E --> E3["NCBI PubMed / Gene / ClinVar (Bio.Entrez)"]
    E --> E4["UniProtKB REST API + AlphaFoldDB"]
    E1 & E2 & E3 & E4 --> D
    D --> F["Stage 3: 4-Tier Deterministic Scorer (GREEN / AMBER / RED / GRAY)"]
    F --> D
    D --> G["Stage 4: Offline Jinja2 Dashboard (reports/index.html) + 270 Dossiers"]
```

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

*(Optional)* Copy `.env.example` to `.env` to set your `NCBI_EMAIL` and an optional free `NCBI_API_KEY` (boosts NCBI Entrez throughput from 2.5 to 8 req/s).

### 2. Run the Full 270-Conjecture Pipeline
```bash
# End-to-end (fetch 270 cards -> ingest -> concurrent live audit -> 270 HTML dossiers)
cca run-all --fetch --workers 6

# Or step by step:
cca fetch-catalog                                # Downloads all 270 cards in official Catalog I order
cca ingest data/conjectures                      # Validates with Pydantic v2 & upserts into SQLite
cca audit --workers 6 --resume                   # Audits pending/changed cards with live progress bar
cca audit --id CONJ-013 --no-cache               # Refresh a single conjecture live
cca report --out reports                         # Generates reports/index.html + 270 HTML dossiers
```

Open `reports/index.html` in any browser (works offline via `file://` or local HTTP server). Filters and search state persist cleanly across dossier navigation and browser Back-button returns (`pageshow` + URL params + `sessionStorage`).

### 3. Run Offline Unit Tests & Linter
```bash
pytest
ruff check src tests
```

---

## License

MIT License — see [LICENSE](LICENSE).
