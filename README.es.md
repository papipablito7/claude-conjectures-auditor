# Claude Conjectures Auditor

> **Idioma:** [English (`README.md`)](README.md) | **Español**  
> **Panel Interactivo en Vivo (GitHub Pages):** **[https://papipablito7.github.io/claude-conjectures-auditor/](https://papipablito7.github.io/claude-conjectures-auditor/)**

**Pipeline 100% determinista de auditoría científica contra registros primarios oficiales que cubre las 270 hipótesis biológicas del catálogo [Claude Conjectures](https://conjectures.claude.com/) de Anthropic (*Catalog I: Genome Gazing*, diciembre de 2026).**

Al publicar sus 270 conjeturas biológicas (*"Scaling agentic discovery reveals anomalous biological phenomena"*), Anthropic admitió abiertamente que algunas hipótesis resultarán falsas, otras podrían estar ya descritas en la literatura y los agentes de IA a veces interpretan estudios previos demasiado al pie de la letra. **Claude Conjectures Auditor** verifica cada conjetura **exclusivamente contra bases de datos científicas primarias y persistentes** (**PubMed, Europe PMC, Crossref, DataCite, OpenAlex, UniProtKB, NCBI Gene y ClinVar** — sin scraping de redes sociales efímeras y sin coste de LLM en el scoring), garantizando que cualquier investigador que clone el repositorio obtenga resultados 100% reproducibles.

---

## Resultados Calibrados del Catálogo Completo (v0.2.0 — 270 / 270 Conjeturas)

| Métrica | Resultado Verificado V0.2 (Solo Fuentes Científicas Primarias) |
| :--- | :--- |
| **Conjeturas Auditadas** | **270 / 270** (100% del *Catalog I: Genome Gazing*, Capítulos I–VIII en orden oficial `1..270`) |
| **Índice Medio de Evidencia y Trazabilidad** | **85,2 / 100** |
| **🟢 VERDE — Verificado / Alta Trazabilidad** | **20** (7,4%) — los 4 hallazgos *wet-lab* preliminares de Anthropic + 16 hipótesis en pruebas activas sin alertas internas |
| **🟡 ÁMBAR — Revisión Manual Requerida** | **250** (92,6%) — `248` solo *in silico*, `11` alertas de control interno divulgadas por Anthropic, `2` datasets metagenómicos agregados, `1` erratum real publicado (`CONJ-013`) |
| **🔴 ROJO — Alerta Crítica Confirmada** | **0** (0,0%) — **0 artículos retractados**, **0 DOIs/PMIDs inexistentes confirmados**, **0 contradicciones directas** |
| **⚪ GRIS — Error Técnico de Verificación** | **0** (0,0%) — **0 timeouts de API ni errores HTTP sin resolver** |
| **Citas Declaradas Verificadas** | **3.650 / 3.650 (100,0%)** identificadores resueltos (`3.482` revisados por pares + `167` preprints + `1` erratum publicado) vía Europe PMC (`3.594`), Crossref (`39`), DataCite (`12`) y PubMed (`5`); más `42` enlaces externos sin DOI |

> **Explora el panel web interactivo de las 270 conjeturas** (tarjetas KPI clicables de 4 severidades, píldoras de Humanos / Organismos, orden oficial del catálogo Cap. I→VIII, barra de búsqueda instantánea, vista Tarjetas/Tabla, persistencia al pulsar Atrás y exportación CSV/JSON): **[`reports/index.html`](reports/index.html)**.  
> **Lee el informe forense y de calibración completo:** **[`INFORME_AUDITORIA_270.md`](INFORME_AUDITORIA_270.md)** (Español) | **[`AUDIT_REPORT_270.md`](AUDIT_REPORT_270.md)** (English).

---

## Tasa de Falsos Positivos y Calibración (Nota de Transparencia)

Un resultado con **0 alertas rojas confirmadas (`0/270 RED`)** solo tiene credibilidad si demuestras que has auditado tu propia herramienta. En nuestra **primera pasada sin calibrar (v0.1)** sobre las 270 conjeturas saltaron inicialmente **5 alertas rojas** y **13 citas sin resolver**. En lugar de publicar esas alertas crudas como "fallos de Anthropic", inspeccionamos manualmente los 5 casos y los 13 DOIs, y lanzamos un subagente independiente de solo lectura (**`ScientificDoubleChecker`**). El diagnóstico demostró que todas las alertas rojas de la v0.1 eran límites técnicos o léxicos de nuestras reglas iniciales:

| Alerta Automática en v0.1 | Conjeturas Afectadas | Causa Raíz Forense (Inspección Manual) | Ajuste de Ingeniería en v0.2 |
| :--- | :---: | :--- | :--- |
| **40 fallos falsos de DOI** *(detectado en v0.1)* | 40 fichas | DOIs clásicos de Elsevier contenían paréntesis codificados (`%28`/`%29`), doble-codificados al consultar Crossref. | Decodificación `urllib.parse.unquote()` en el importador y en todos los clientes de citas. |
| **11 DOIs "no resueltos"** (`SINGLE_UNRESOLVED_CITATION`) | `CONJ-012`, `042` (+8 fichas de código genético), `305` | DOIs 100% reales de tesis doctorales (`10.3929/ethz-b-000706553`, `10.25560/130543`) y Dryad (`10.5061/dryad.6gr08`) registrados en **DataCite**, no en Crossref. | Añadidos **`DataCiteClient`** y **`OpenAlexClient`** en cascada → **3.650 / 3.650 (100%)** resueltos. |
| **2 DOIs de revista fallidos** (`CONJ-001`, `CONJ-005`) | `CONJ-001`, `CONJ-005` | Artículos reales de *NAR* (`10.1093/nar/gkx661`) y *Nature Immunology* (`10.1038/ni920`) que sufrieron timeouts transitorios. | Reintentos con *backoff* exponencial y separación estricta entre **`GRIS — Error Técnico`** y **`ROJO — 404 Confirmado`**. |
| **2 falsos `UNGROUNDED_ENTITY` en ROJO** (`CONJ-233`, `CONJ-313`) | `CONJ-233`, `CONJ-313` | Anthropic **sí** incluía accesiones persistentes (`OpenNeuro ds005127`/`ds008792`, `PMC10892097`, `PMC3296691`, DOIs), omitidas por nuestra regex v0.1. | Ampliado el extractor de accesiones (`ds\d{6}`, `PMC\d+`, `doi:...` en bloques de datos). |
| **2 `UNGROUNDED_ENTITY` sobre-severos** (`CONJ-137`, `CONJ-242`) | `CONJ-137`, `CONJ-242` | Bloques de datos que describen conteos metagenómicos agregados sin listar IDs individuales por genoma: es un matiz de reproducibilidad, no una entidad falsa. | Reclasificados a **`ÁMBAR` (`AGGREGATE_DATA_ONLY`)**. |
| **1 falso `PRIOR_ART_DUPLICATION` en ROJO** (`CONJ-287`) + 5 falsos solapamientos en borrador v0.2 | `CONJ-287` (y `038`, `166`, `228`, `235`, `293`) | Etiquetas genéricas (`"crispr"`, `"freshwater"`, `"gene loss"`, `"protein folds"`) emparejaban artículos no relacionados (ej. edición genética en *Betta fish* o un modelo teórico de 2007). | Exclusión de términos genéricos y reclasificación de coincidencias léxicas automáticas a **`ÁMBAR`** (revisión manual, nunca ROJO automático). |
| **Auditoría del subagente Double-Check (6 correcciones)** | `CONJ-013`, `233`, `293`, UI | El subagente independiente detectó caché v0.1 sin campo `registry` (al refrescarlo apareció un **erratum real publicado** en `CONJ-013`, `10.1039/c7ee00135e`), etiquetas XML en títulos PubMed, riesgo latente de timeout NCBI como 404 y triple render inicial en JS. | Corregidos los 6 hallazgos; `CONJ-293` ascendió a **VERDE (88,0)** y `CONJ-013` quedó marcado como **`ÁMBAR · ERRATUM`**. |

**Conclusión metodológica:** Documentar cómo pasamos de **5 falsos rojos y 13 DOIs fallidos en v0.1** a **0 falsos rojos y 100% de citas verificadas en v0.2** aporta garantías auditables de que cada aviso restante (`ÁMBAR` erratum, `ÁMBAR` controles internos fallidos de Anthropic, `ÁMBAR` datos agregados y `ÁMBAR` preprints) es una señal real y verificada.

---

## Modelo de 4 Niveles de Severidad (Código e Interfaz)

| Severidad | Estado | Criterio Determinista Exacto |
| :---: | :--- | :--- |
| 🟢 **`GREEN`** | **Verificado / Alta Trazabilidad** | Puntuación ≥ 75, cero alertas ROJAS/GRISES/ÁMBAR, 100% de citas verificadas sin retracciones, anclaje persistente en BBDD y validación experimental preliminar o en curso. |
| 🟡 **`AMBER`** | **Revisión Manual Requerida** | Trazable en registros primarios sin alertas críticas, pero requiere revisión experta: solo *in silico*, **erratum/corrigendum** publicado (ej. `CONJ-013`), dependencia mayoritaria de preprints, baja coincidencia léxica, solapamiento candidato en literatura, datos agregados (`CONJ-137`, `242`) o control interno negativo divulgado por Anthropic (11 fichas). |
| 🔴 **`RED`** | **Alerta Crítica Confirmada** | Reservado exclusivamente a fallos objetivos confirmados: **estudio retractado** en registros oficiales, **HTTP 404 confirmado** en los 5 registros (sin errores de red) o contradicción científica directa. |
| ⚪ **`GRAY`** | **Error Técnico de Verificación** | Separa estrictamente fallos de infraestructura de fallos científicos: timeout de API, HTTP 429/5xx o falta de metadatos en origen que impide verificar. |

---

## Instalación y Uso Rápido

### 1. Instalación
```bash
git clone <url-de-tu-repositorio>
cd claude-conjectures-auditor

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

*(Opcional)* Copia `.env.example` a `.env` para añadir `NCBI_EMAIL` y una `NCBI_API_KEY` gratuita (acelera NCBI Entrez de 2,5 a 8 req/s).

### 2. Ejecutar el Pipeline Completo (270 Conjeturas)
```bash
cca run-all --fetch --workers 6

# O paso a paso:
cca fetch-catalog                 # Descarga las 270 fichas en el orden oficial del Catálogo I
cca ingest data/conjectures       # Valida con Pydantic v2 e ingesta en SQLite
cca audit --workers 6 --resume    # Audita solo fichas pendientes o modificadas
cca report --out reports          # Genera reports/index.html + los 270 dossieres HTML
```

Abre `reports/index.html` en cualquier navegador (100% offline). Los filtros y la búsqueda se conservan al entrar a cualquier dossier y pulsar el botón **Atrás** del navegador.

### 3. Tests Unitarios (100% Offline) y Linter
```bash
pytest
ruff check src tests
```

---

## Licencia

Licencia MIT — ver [LICENSE](LICENSE).
