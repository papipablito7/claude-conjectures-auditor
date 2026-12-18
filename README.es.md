# Claude Conjectures Auditor

> **Idioma:** [English (`README.md`)](README.md) | **Español**

**Pipeline reproducible y trazable de auditoría científica para el catálogo [Claude Conjectures](https://conjectures.claude.com/) de Anthropic (*Catalog I: Genome Gazing*, 270 conjeturas biológicas generadas por IA).**

Al publicar sus 270 conjeturas biológicas (*"Scaling agentic discovery reveals anomalous biological phenomena"*), Anthropic admitió de forma transparente que algunas hipótesis resultarán falsas, otras podrían estar ya descritas en la literatura científica y los agentes de IA a veces interpretan estudios previos demasiado al pie de la letra. **Claude Conjectures Auditor** resuelve exactamente ese problema: verifica de forma determinista y trazable si cada afirmación biológica cuenta con respaldo real en bases de datos científicas primarias y genera **Dossieres Preliminares de Auditoría estilo I+D / Regulatory Affairs** en HTML para que cualquier experto pueda auditar cada línea en segundos.

---

## Resultados del MVP (4 Conjeturas Reales de `conjectures.claude.com`)

Este MVP incluye **4 fichas reales** extraídas directamente del catálogo oficial de Anthropic y auditadas en vivo contra **PubMed (`Bio.Entrez`)**, **Europe PMC (incluyendo preprints bioRxiv/medRxiv)**, **Crossref**, **UniProtKB**, **NCBI Gene** y **ClinVar**:

| ID Dossier | Catálogo # | Hipótesis Biológica | Organismo | Estado Anthropic | Citas Verificadas | Índice | Semáforo | Dossier HTML |
| :--- | :---: | :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| `CONJ-032-EBG` | [#32](https://conjectures.claude.com/genome-gazing/32) | El sustrato natural de la β-galactosidasa Ebg de *E. coli* es la galactosil-hidroxilisina del colágeno | *E. coli* K-12 MG1655 | Wet-lab preliminar | 9/9 DOIs (+1 tesis) | **87.4 / 100** | 🟢 **VERDE** | [Abrir Dossier](reports/dossiers/conj-032-ebg.html) |
| `CONJ-031-FRIDGE` | [#31](https://conjectures.claude.com/genome-gazing/31) | Familia de nucleasas RuvC de fagos (FRIDGE) guiadas por dos ARN de 5 nt para cortar ADN de 8 pb | Bacteriófagos (*PauloDiaboli*) | Wet-lab preliminar | 9/9 DOIs | **89.8 / 100** | 🟢 **VERDE** | [Abrir Dossier](reports/dossiers/conj-031-fridge.html) |
| `CONJ-025-LINC03112` | [#25](https://conjectures.claude.com/genome-gazing/25) | El ARN no codificante cerebral humano `LINC03112` codifica una microproteína transmembrana conservada de 42 aa | *Homo sapiens* | Solo *in silico* | 10/10 DOIs | **89.8 / 100** | 🟡 **AMARILLO** | [Abrir Dossier](reports/dossiers/conj-025-linc03112.html) |
| `CONJ-026-RNASEL` | [#26](https://conjectures.claude.com/genome-gazing/26) | Las células humanas religan y traducen ARNm cortados por la enzima antiviral RNase L (vínculo lupus / VHB) | *Homo sapiens* | Solo *in silico* | 10/10 (DOIs + PMCIDs) | **84.0 / 100** | 🟡 **AMARILLO** | [Abrir Dossier](reports/dossiers/conj-026-rnasel.html) |

> Explora el panel resumen interactivo (filtrable por semáforo, grupo de organismo y búsqueda): **[`reports/index.html`](reports/index.html)**.

---

## Arquitectura (Pipeline de 4 Pasos: Escalable de 4 → 270)

```mermaid
flowchart TD
    A["Fichas del Catálogo Anthropic (data/conjectures/*.json)"] --> B["Paso 1: Ingesta + Validación Pydantic v2 (+ SHA-256)"]
    B --> C[("Base de Datos SQLite (data/audit.db)")]
    C --> D["Paso 2: Orquestador de Verificación (Caché HTTP SQLite + Rate Limiter)"]
    D --> D1["PubMed / Bio.Entrez (Citas + Prior Art)"]
    D --> D2["Europe PMC + Crossref (Preprints, DOIs, PMCIDs, Retracciones)"]
    D --> D3["UniProtKB + NCBI Gene (Existencia, Revisión, Dominios, AlphaFold)"]
    D --> D4["ClinVar / Bio.Entrez (Variantes Patogénicas Humanas)"]
    D1 & D2 & D3 & D4 --> C
    C --> E["Paso 3: Índice de Evidencia Determinista (0-100) + Semáforo Regulatorio"]
    E --> C
    C --> F["Paso 4: Generador Jinja2 (Dossieres HTML + Panel index.html)"]
```

### Aspectos Clave del Diseño
- **Fuente de verdad en JSON versionable → SQLite histórico:** Cada ficha del catálogo se valida con **Pydantic v2** (`data/conjectures/*.json`), se calcula su huella `SHA-256` y se ingesta de forma idempotente en tablas normalizadas de SQLite (`conjectures`, `audit_runs`, `citations_checked`, `literature_hits`, `protein_gene_records`, `clinical_summaries`, `audit_scores`).
- **Auditoría 100% determinista (sin coste de APIs de LLM):** Todas las verificaciones se ejecutan contra APIs científicas públicas oficiales y registran las *queries* exactas dentro de cada dossier.
- **Verificación de citas y detección de retracciones:** Comprueba la existencia real de PMIDs, DOIs y PMCIDs en Crossref, Europe PMC y PubMed, mide la alineación léxica con la afirmación de Claude y dispara alertas rojas ante citas inexistentes o **artículos retractados**.
- **Búsqueda independiente de *Prior Art* y *Preprints*:** Consulta PubMed y Europe PMC (incluyendo `bioRxiv`/`medRxiv`) excluyendo los artículos ya citados por Anthropic, para detectar contradicciones o descubrimientos previos equivalentes.
- **Caché local persistente y *Rate Limiting*:** `.cache/api_cache.db` + limitador por dominio respetando las políticas de NCBI (`2.5 req/s` sin clave, `8 req/s` con `NCBI_API_KEY` gratuita). Re-ejecutar la auditoría de las 4 conjeturas desde caché tarda **~1.2 segundos**.
- **Dossieres HTML autocontenidos listos para PDF:** Plantillas Jinja2 sin dependencias externas (CSS `@media print`), con enlaces directos a cada PMID, DOI, accesión UniProt, AlphaFoldDB, NCBI Gene y ClinVar, además de un plan de experimentos *wet-lab* pendientes.

---

## Índice de Evidencia y Semáforo Regulatorio

Cada conjetura obtiene una puntuación transparente de **0 a 100** con **pesos adaptativos** (para que organismos bacterianos o fagos no sean penalizados por no tener variantes clínicas humanas en ClinVar):

| Dimensión | Peso Humano | Peso No Humano | Qué evalúa |
| :--- | :---: | :---: | :--- |
| **1. Trazabilidad e Integridad de Citas** | 25% | 25% | Resolución oficial de PMIDs/DOIs/PMCIDs, coherencia con la afirmación, cero retracciones |
| **2. Anclaje en BBDD y Brecha de Novedad** | 25% | 30% | Existencia en UniProtKB y NCBI Gene; confirmación de función no caracterizada o abierta |
| **3. Novedad en Literatura (*Prior Art* / Refutación)** | 25% | 30% | Escaneo independiente en PubMed y Europe PMC/bioRxiv buscando refutaciones o duplicados |
| **4. Relevancia Clínica Humana (ClinVar)** | 15% | *N/A (0%)* | Variantes patogénicas / probablemente patogénicas asociadas al gen humano |
| **5. Madurez Experimental (*In Silico* vs. *Wet-Lab*)** | 10% | 15% | Diferencia hipótesis puramente computacionales de hallazgos con validación preliminar |

### Reglas del Semáforo
- 🟢 **VERDE (Alta trazabilidad / Novedad sólida):** Puntuación ≥ 75, sin alertas críticas, citas verificadas, brecha biológica respaldada en BBDD y sin contradicciones ni *prior art* duplicado.
- 🟡 **AMARILLO (Requiere revisión experta):** Puntuación entre 45 y 74 **o** alerta amarilla (ej. hipótesis 100% *in silico* pendiente de demostración *wet-lab*, solapamiento parcial en literatura o cita aislada sin resolver).
- 🔴 **ROJO (Alerta de contradicción, *prior art* o trazabilidad):** Puntuación < 45 **o** disparador duro (*hard flag*): cita retractada, citas alucinadas/inexistentes, contradicción directa en literatura, *prior art* duplicado fuerte o entidad biológica sin anclaje en bases de datos.

---

## Instalación y Uso Rápido

### 1. Instalación
```bash
git clone <url-de-tu-repositorio>
cd claude-conjectures-auditor

python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -e ".[dev]"
```

*(Opcional)* Copia `.env.example` a `.env` para configurar tu `NCBI_EMAIL` y una `NCBI_API_KEY` gratuita (muy recomendable antes de escalar a las 270 conjeturas):
```bash
cp .env.example .env
```

### 2. Ejecutar el Pipeline Completo
```bash
# Ejecutar los 4 pasos de una sola vez (ingesta -> auditoría en vivo -> dossieres HTML)
cca run-all

# O paso a paso:
cca ingest data/conjectures
cca audit                     # Usa --id CONJ-032-EBG para una sola ficha, o --no-cache para refrescar
cca report --out reports
```

Abre `reports/index.html` en tu navegador para revisar el panel resumen y cada dossier individual.

### 3. Tests Unitarios (100% Offline) y Linter
```bash
pytest
ruff check src tests
```

---

## Hoja de Ruta para Escalar de 4 a 270 Conjeturas

La arquitectura está preparada para absorber todo el catálogo sin reescribir el núcleo:
1. **Ingesta masiva del catálogo:** La estructura oficial de `conjectures.claude.com` (`/data/index.json` + páginas `/genome-gazing/{slug}`) encaja 1:1 con el esquema Pydantic `ConjectureInput`. Basta añadir los 270 archivos JSON en `data/conjectures/` y ejecutar `cca run-all`.
2. **Ejecución masiva segura y reanudable:** Con una `NCBI_API_KEY` gratuita en `.env` (10 req/s) y el caché persistente `.cache/api_cache.db`, auditar las 270 fichas es rápido, respetuoso con las APIs y reanudable ante cualquier corte de red.
3. **Capa semántica opcional:** Sobre este motor determinista se puede acoplar en una fase posterior un módulo opcional basado en LLM para lectura profunda de *abstracts* completos manteniendo las puntuaciones base 100% reproducibles.

---

## Licencia

Licencia MIT — ver [LICENSE](LICENSE).
