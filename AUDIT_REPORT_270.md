# Independent V0.2 Scientific Audit of Anthropic's 270 Claude Conjectures: Calibration, False Positives & Verified Findings

**Audit Version:** v0.2.0 (December 2026)  
**Catalog Audited:** Anthropic — *Claude Conjectures · Catalog I: Genome Gazing* (270/270 biological hypotheses)  
**Registries Queried (100% deterministic primary scientific sources only):** **PubMed (`Bio.Entrez`)**, **Europe PMC**, **Crossref**, **DataCite**, **OpenAlex**, **UniProtKB**, **NCBI Gene**, and **ClinVar** (zero ephemeral social media scraping, zero LLM scoring).  
**Independent QA Verification:** Audited by read-only **`ScientificDoubleChecker`** subagent (6 subtle defects detected, fixed, and re-verified).

---

## 1. Executive Summary (Calibrated 4-Tier Severity Breakdown)

| Severity / Metric | Verified V0.2 Result (270 / 270) |
| :--- | :--- |
| **Conjectures Audited** | **270 / 270** (100% of Catalog I, Chapters I–VIII in official order `1..270`) |
| **Mean Evidence & Traceability Score** | **85.2 / 100** |
| **🟢 GREEN — Verified / High Traceability** | **20** (**7.4%**) — all 4 Anthropic preliminary wet-lab findings + 16 actively tested conjectures without internal caveats |
| **🟡 AMBER — Manual Review Required** | **250** (**92.6%**) — `248` computational-only (*in silico*), `11` Anthropic internal stress-test caveats, `2` aggregate-only datasets, `1` **real published erratum** (`CONJ-013`) |
| **🔴 RED — Confirmed Critical Alert** | **0** (**0.0%**) — **0 retracted studies**, **0 confirmed 404 DOIs/PMIDs**, **0 direct contradictions** |
| **⚪ GRAY — Technical Verification Error** | **0** (**0.0%**) — **0 unresolved API timeouts or HTTP errors** |
| **Declared Citations Audited** | **3,692 total:** **3,650 / 3,650 (100.0%)** machine-resolvable identifiers verified (`3,482` peer-reviewed + `167` preprints + `1` published erratum) via Europe PMC (`3,594`), Crossref (`39`), DataCite (`12`), and PubMed (`5`); plus `42` external non-DOI URLs |

---

## 2. Auditing the Auditor: Forensic Autopsy of the 5 v0.1 RED Alerts

Our uncalibrated v0.1 run initially flagged **5 RED alerts** and **13 unresolved DOIs**. Manual inspection of all 5 conjectures and all 13 DOIs across primary registries revealed every v0.1 RED alert was an automated heuristic or registry-coverage gap—proving why auditing your own pipeline is essential:

1. **All 13 unresolved DOIs were valid, non-retracted works (0 hallucinated citations):**
   - **11 of 13** were genuine **DataCite DOIs** (ETH Zurich doctoral thesis `10.3929/ethz-b-000706553` cited across 9 genetic-code cards, Imperial College thesis `10.25560/130543` in `CONJ-012`, and Dryad dataset `10.5061/dryad.6gr08` in `CONJ-305`). Adding **`DataCiteClient`** + **`OpenAlexClient`** resolved 100% of them.
   - **2 of 13** (`10.1093/nar/gkx661` in `CONJ-001`, `10.1038/ni920` in `CONJ-005`) were valid *NAR* and *Nature Immunology* articles that hit transient batch timeouts. Adding retries and separating **`GRAY — Technical Error`** from **`RED — Confirmed 404`** permanently eliminated timeout false positives.
2. **`CONJ-233` (Human sleep MRI) & `CONJ-313` (T4-like phage leaders) — Regex False Positives:**
   - Anthropic **did** cite persistent primary anchors (`OpenNeuro ds005127`, `ds008792`, `doi:10.18112/openneuro.ds005127.v2.0.3`, `PMC10892097`, `PMC3296691`), missed by our v0.1 regex.
3. **`CONJ-287` (Cas9 long CRISPR repeats) — Broad Lexical False Positive:**
   - The 2 v0.1 hits (*Fanzor* 2023 and *Betta fish* 2023) matched broad tags (`"crispr"`, `"freshwater"`). Filtering generic topic tags and classifying automated overlap as **AMBER** resolved the false positive, while accurately surfacing Anthropic's own harsh internal caveat (`"refuting the conjecture unless that rule is set aside as badly framed"`).
4. **`CONJ-137` (Asgard archaea) & `CONJ-242` (*Patescibacteriota*) — Reclassified to AMBER (`AGGREGATE_DATA_ONLY`):**
   - Aggregate genome counts without individual per-sequence IDs represent a reproducibility caveat (AMBER), not a fabricated biological claim (RED).

---

## 3. Verified Real Findings That Survived V0.2 Calibration

- **1 Real Published Erratum (`CITATION_ERRATUM`):** [`CONJ-013`](reports/dossiers/conj-013.html) cites `doi:10.1039/c7ee00135e` (*Energy & Environmental Science*, 2017), flagged by Crossref with an official published correction → cleanly surfaced as **`AMBER · ERRATUM`**.
- **11 Verified Internal Stress-Test Caveats (`INTERNAL_STRESS_TEST_CAVEAT`, 11/11 confirmed genuine):** Anthropic's own limitations explicitly disclose failed or borderline internal controls on `CONJ-092`, `101`, `137`, `175` (*being tested*), `233`, `234`, `242`, `287`, `294` (*being tested*), `312`, and `313`.
- **167 Verified Preprints (`VERIFIED_PREPRINT`):** Individually tagged **`AMBER · PREPRINT`** across dossiers so human reviewers can check for peer-reviewed updates.
- **248 / 270 Conjectures Remain Computational-Only (91.9%), Including All 12 Human Entries:** High-value human targets (`ADAR` with 1,803 ClinVar records, `RNASEL` with 213, `MITD1` with 177, `LINC03112` with 113 and uncharacterized UniProt `A0AAV1H1H8`) all await wet-lab proof.

---

## 4. Independent Double-Check & Browser Verification

- **`ScientificDoubleChecker` Subagent:** Verified 270/270 `catalog_order` contiguity (`1..270`), 3,650/3,650 citation verification, and surfaced 6 subtle defects (stale v0.1 Crossref cache metadata, 5 draft prior-art false positives blocking `CONJ-293` from GREEN, unstripped PubMed XML tags, latent NCBI PMID timeout handling, organism topic leakage, and triple JS render) — all 6 fixed and re-tested (`18/18 pytest`, `0 ruff errors`).
- **Live Browser Verification:** Confirmed 6/6 interactive UI checks on `reports/index.html`, including clicking the Green KPI filter, navigating into a dossier, pressing **Browser Back**, and verifying the exact filtered state persists cleanly without re-toggling colors.

---

### Interactive Deliverables
- **Live Interactive Dashboard (GitHub Pages):** [https://papipablito7.github.io/claude-conjectures-auditor/](https://papipablito7.github.io/claude-conjectures-auditor/)
- **Local / Pages Build (`docs/`):** [`docs/index.html`](docs/index.html) | [`reports/index.html`](reports/index.html)
- **Full SQLite Audit Store:** [`data/audit.db`](data/audit.db)
- **Documentation & Calibration:** [`README.md`](README.md) | [`README.es.md`](README.es.md)
