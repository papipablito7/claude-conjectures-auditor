# Claude Conjectures Auditor

> **Idioma:** [English (`README.md`)](README.md) | **Español**

**Pipeline reproducible y trazable de auditoría científica que cubre las 270 hipótesis biológicas completas del catálogo [Claude Conjectures](https://conjectures.claude.com/) de Anthropic (*Catalog I: Genome Gazing*, diciembre de 2026).**

Al publicar sus 270 conjeturas biológicas (*"Scaling agentic discovery reveals anomalous biological phenomena"*), Anthropic admitió abiertamente que algunas hipótesis generadas por la IA resultarán falsas, otras podrían estar ya descritas en la literatura científica y los agentes a veces interpretan estudios previos demasiado al pie de la letra. **Claude Conjectures Auditor** aborda ese problema a escala de todo el catálogo: descarga, valida y audita las **270 conjeturas** de forma determinista contra bases de datos científicas primarias y genera **270 Dossieres Preliminares de Auditoría estilo I+D / Regulatory Affairs** en HTML más un **panel portfolio filtrable (`reports/index.html`)**.

---

## Resultados de la Auditoría Completa en Vivo (270 / 270 Conjeturas)

Las **270 conjeturas oficiales** se descargaron directamente desde `https://conjectures.claude.com/data/index.json` (y sus fichas `page.json` individuales) y se auditaron en vivo contra **PubMed (`Bio.Entrez`)**, **Europe PMC (búsquedas *batch* + *preprints*)**, **Crossref**, **UniProtKB**, **NCBI Gene** y **ClinVar**:

| Métrica | Resultado del Catálogo Completo |
| :--- | :--- |
| **Conjeturas Auditadas** | **270 / 270** (100% del *Catalog I: Genome Gazing*, los 8 capítulos y 10 grupos de organismos) |
| **Índice Medio de Evidencia y Trazabilidad** | **83.7 / 100** |
| **🟢 VERDE — Alta Trazabilidad y Novedad Sólida** | **22** (8.1%) — incluye los 4 hallazgos con validación *wet-lab* preliminar de Anthropic + 18 en pruebas activas |
| **🟡 AMARILLO — Revisión Experta (*In Silico* / Parcial)** | **243** (90.0%) — hipótesis computacionales trazables pendientes de validación experimental |
| **🔴 ROJO — Alerta de *Prior Art* o Anclaje** | **5** (1.9%) — 1 solapamiento fuerte de *prior art* (`CONJ-287`) + 4 entradas sin accesiones estándar en BBDD primarias |
| **Citas Declaradas Auditadas** | **3.686 en total** — **3.631 / 3.644 (99.6%)** DOIs/PMCIDs/PMIDs verificados oficialmente; **0 retractadas**; 13 citas aisladas sin resolver; 42 fuentes externas sin DOI |
| **Resultados Independientes de Literatura** | **594** artículos no citados por Anthropic en PubMed/Europe PMC (`4` señales de *prior art*, `97` contexto, `493` *background*) |

> **Explora el panel interactivo de las 270 conjeturas** (filtros por Semáforo, Organismo, Capítulo, Estado de Validación, ordenación, buscador en vivo y exportación a CSV): **[`reports/index.html`](reports/index.html)**.  
> **Lee el informe publicable completo con la autopsia de los 5 casos rojos y patrones sistémicos:** **[`INFORME_AUDITORIA_270.md`](INFORME_AUDITORIA_270.md)**.

### Dossieres Destacados (Ejemplos Verde, Amarillo y Rojo)

| ID Dossier | Catálogo # | Hipótesis Biológica | Organismo | Estado | Índice | Semáforo | Dossier HTML |
| :--- | :---: | :--- | :--- | :--- | :---: | :---: | :--- |
| `CONJ-033` | [#33](https://conjectures.claude.com/genome-gazing/33) | Corales pétreos codifican homólogos catalíticamente activos de la enzima de restricción bacteriana Eco29kI | Invertebrados | Wet-lab preliminar | **94.3 / 100** | 🟢 **VERDE** | [Abrir Dossier](reports/dossiers/conj-033.html) |
| `CONJ-031` | [#31](https://conjectures.claude.com/genome-gazing/31) | Nucleasas RuvC de fagos (FRIDGE) con doble ARN guía de 5 nt que cortan ADN de 8 pb | Fagos | Wet-lab preliminar | **89.8 / 100** | 🟢 **VERDE** | [Abrir Dossier](reports/dossiers/conj-031.html) |
| `CONJ-034` | [#34](https://conjectures.claude.com/genome-gazing/34) | Genomas animales contienen inteínas auto-splicing que se mueven entre ADN polimerasas | Invertebrados | Wet-lab preliminar | **89.8 / 100** | 🟢 **VERDE** | [Abrir Dossier](reports/dossiers/conj-034.html) |
| `CONJ-032` | [#32](https://conjectures.claude.com/genome-gazing/32) | El sustrato natural de la β-galactosidasa Ebg de *E. coli* es Gal-Hyl del colágeno | *E. coli* K-12 | Wet-lab preliminar | **87.4 / 100** | 🟢 **VERDE** | [Abrir Dossier](reports/dossiers/conj-032.html) |
| `CONJ-025` | [#25](https://conjectures.claude.com/genome-gazing/25) | El ARN no codificante cerebral humano `LINC03112` codifica un péptido transmembrana de 42 aa | *Homo sapiens* | Solo *in silico* | **89.8 / 100** | 🟡 **AMARILLO** | [Abrir Dossier](reports/dossiers/conj-025.html) |
| `CONJ-026` | [#26](https://conjectures.claude.com/genome-gazing/26) | Las células humanas religan y traducen ARNm cortados por RNase L antiviral (lupus/VHB) | *Homo sapiens* | Solo *in silico* | **84.0 / 100** | 🟡 **AMARILLO** | [Abrir Dossier](reports/dossiers/conj-026.html) |
| `CONJ-287` | [#287](https://conjectures.claude.com/genome-gazing/287) | Repeticiones CRISPR bacterianas inusualmente largas (alerta `PRIOR_ART_DUPLICATION`) | Bacterias | Solo *in silico* | **64.8 / 100** | 🔴 **ROJO** | [Abrir Dossier](reports/dossiers/conj-287.html) |

---

## Arquitectura (Pipeline Completo para 270 Conjeturas)

```mermaid
flowchart TD
    A["conjectures.claude.com (/data/index.json + 270 page.json)"] --> B["cca fetch-catalog -> 270 Fichas JSON (data/conjectures/)"]
    B --> C["Paso 1: Ingesta + Validación Pydantic v2 (+ SHA-256)"]
    C --> D[("Base de Datos SQLite WAL (data/audit.db)")]
    D --> E["Paso 2: Verificador Concurrente (6 Workers + Caché SQLite + Rate Limiter)"]
    E --> E1["Europe PMC Batch Lookup + Preprints (DOIs, PMCIDs, PMIDs)"]
    E --> E2["PubMed / Bio.Entrez + Crossref Fallback (Prior Art + Retracciones)"]
    E --> E3["UniProtKB + NCBI Gene (Existencia, Revisión, Dominios, AlphaFold)"]
    E --> E4["ClinVar / Bio.Entrez (Variantes Patogénicas Humanas)"]
    E1 & E2 & E3 & E4 --> D
    D --> F["Paso 3: Índice de Evidencia Determinista (0-100) + Semáforo Regulatorio"]
    F --> D
    D --> G["Paso 4: Jinja2 — 270 Dossieres HTML + Panel index.html Filtrable"]
```

### Aspectos Clave de Ingeniería
- **Importador Oficial del Catálogo (`cca fetch-catalog`):** Descarga y parsea las 270 páginas `page.json` directamente desde `conjectures.claude.com`, extrayendo hipótesis, mecanismos, evidencia bioinformática, limitaciones, accesiones primarias (`RefSeq`/`GenBank`/`SRA`/`GEO`/`BioProject`/`PRIDE`/`Ensembl`/`PDB`) y las 3.686 referencias con DOIs/PMCIDs/PMIDs normalizados.
- **Ejecución Masiva Rápida y Reanudable:** Consultas *batch* en Europe PMC (hasta 12 DOIs/PMCIDs/PMIDs por petición), caché SQLite *thread-safe* (`.cache/api_cache.db`), *rate limiting* por dominio, SQLite en modo WAL y reanudación incremental (`--resume`) por huella `SHA-256`. Auditar las 270 conjeturas en vivo tarda **~5 minutos** y re-auditar cambios concretos solo unos segundos.
- **Verificación 100% Determinista (Sin Coste de APIs de LLM):** Cada puntuación, regla y semáforo es completamente reproducible y auditable, con la lista exacta de consultas ejecutadas al pie de cada dossier.
- **Dossieres HTML Offline Listos para PDF + Exportación CSV:** Los 270 dossieres y el panel `reports/index.html` funcionan offline sin dependencias externas e incluyen CSS `@media print` para exportar a PDF desde el navegador.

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

*(Opcional)* Copia `.env.example` a `.env` para configurar tu `NCBI_EMAIL` y una `NCBI_API_KEY` gratuita (acelera NCBI Entrez de 2.5 a 8 req/s).

### 2. Ejecutar el Pipeline Completo (270 Conjeturas)
```bash
# Ejecutar todo de una sola vez (descargar 270 fichas -> ingesta -> auditoría en vivo -> 270 dossieres HTML)
cca run-all --fetch --workers 6

# O paso a paso:
cca fetch-catalog                                # Descarga las 270 fichas en data/conjectures/
cca ingest data/conjectures                      # Valida con Pydantic v2 e ingesta en SQLite
cca audit --workers 6 --resume                   # Audita solo las fichas pendientes o modificadas
cca audit --id CONJ-032 --no-cache               # Re-audita en directo una sola ficha
cca report --out reports                         # Genera reports/index.html + los 270 dossieres HTML
```

Abre `reports/index.html` en cualquier navegador para filtrar, ordenar, exportar a CSV o abrir cualquiera de los 270 dossieres.

### 3. Tests Unitarios (100% Offline) y Linter
```bash
pytest
ruff check src tests
```

---

## Licencia

Licencia MIT — ver [LICENSE](LICENSE).
