# Auditoría Independiente V0.2 de las 270 Conjeturas de Claude: Calibración, Falsos Positivos y Hallazgos Reales

**Versión de auditoría:** v0.2.0 (diciembre de 2026)  
**Catálogo auditado:** Anthropic — *Claude Conjectures · Catalog I: Genome Gazing* (270/270 hipótesis biológicas)  
**Fuentes verificadas (100% deterministas y primarias):** **PubMed (`Bio.Entrez`)**, **Europe PMC**, **Crossref**, **DataCite**, **OpenAlex**, **UniProtKB**, **NCBI Gene** y **ClinVar** (cero scraping de redes sociales efímeras, cero sesgo de LLM en el scoring).  
**Doble verificación independiente:** Certificado emitido por el subagente de solo lectura **`ScientificDoubleChecker`** con 6 correcciones aplicadas y re-verificadas.

---

## 1. Resumen Ejecutivo (Semáforo Calibrado de 4 Niveles)

| Severidad / Indicador | Resultado Calibrado V0.2 (270 / 270) |
| :--- | :--- |
| **Conjeturas auditadas** | **270 / 270** (100% del Catálogo I, Capítulos I–VIII en orden oficial `1..270`) |
| **Índice medio de evidencia y trazabilidad** | **85,2 / 100** |
| **🟢 VERDE — Verificado / Alta Trazabilidad** | **20** (**7,4%**) — los 4 hallazgos con *wet-lab* preliminar + 16 en pruebas activas sin alertas internas |
| **🟡 ÁMBAR — Revisión Manual Requerida** | **250** (**92,6%**) — `248` solo *in silico*, `11` controles internos negativos divulgados por Anthropic, `2` datasets agregados sin IDs individuales, `1` **erratum publicado real** (`CONJ-013`) |
| **🔴 ROJO — Alerta Crítica Confirmada** | **0** (**0,0%**) — **0 estudios retractados**, **0 DOIs/PMIDs inexistentes confirmados**, **0 contradicciones directas** |
| **⚪ GRIS — Error Técnico de Verificación** | **0** (**0,0%**) — **0 timeouts ni errores HTTP sin resolver** |
| **Citas bibliográficas auditadas** | **3.692 citas totales:** **3.650 / 3.650 (100,0%)** identificadores verificados (`3.482` artículos revisados por pares + `167` preprints + `1` erratum publicado) vía Europe PMC (`3.594`), Crossref (`39`), DataCite (`12`) y PubMed (`5`); más `42` enlaces externos sin DOI |

---

## 2. Inspección Forense de las 5 Alertas Rojas de la v0.1 (Por Qué Auditamos Nuestro Propio Auditor)

En nuestra primera ejecución automatizada (v0.1) saltaron **5 alertas ROJAS** y **13 DOIs no resueltos**. Ante la pregunta legítima de si una compañía como Anthropic había publicado errores reales o si nuestra propia herramienta generaba falsos positivos, inspeccionamos manualmente uno a uno los **5 casos rojos** y los **13 DOIs** directamente contra los `page.json` originales y las 5 APIs primarias:

1. **Los 13 DOIs sin resolver eran 100% válidos (0 citas alucinadas):**
   - **11 de 13** eran DOIs reales registrados en **DataCite** (la tesis doctoral de ETH Zurich `10.3929/ethz-b-000706553` citada en 9 fichas de código genético, la tesis del Imperial College `10.25560/130543` en `CONJ-012` y el dataset Dryad `10.5061/dryad.6gr08` en `CONJ-305`). Crossref devolvía 404 simplemente porque pertenecen a DataCite. Al incorporar **`DataCiteClient`** y **`OpenAlexClient`**, resolvieron al 100%.
   - **2 de 13** (`10.1093/nar/gkx661` en `CONJ-001` y `10.1038/ni920` en `CONJ-005`) eran artículos legítimos de *Nucleic Acids Research* y *Nature Immunology* que habían sufrido un **timeout transitorio** en la primera pasada. Por eso separamos **`GRIS — Error Técnico`** de **`ROJO — 404 Confirmado`** y añadimos reintentos con *backoff*.
2. **`CONJ-233` (MRI sueño humano) y `CONJ-313` (fagos T4-like) — Falsos positivos de regex (`UNGROUNDED_ENTITY`):**
   - Anthropic **sí** incluía identificadores persistentes en sus bloques de datos (`OpenNeuro ds005127`, `ds008792`, `doi:10.18112/openneuro.ds005127.v2.0.3`, `PMC10892097`, `PMC3296691`). Tras ampliar la extracción de accesiones, ambos quedaron correctamente anclados y pasaron a **ÁMBAR** (por sus limitaciones internas reales, descritas más abajo).
3. **`CONJ-287` (Cas9 / repeticiones CRISPR largas) — Falso positivo léxico (`PRIOR_ART_DUPLICATION`):**
   - Los 2 artículos que dispararon el rojo en v0.1 (*Fanzor* 2023 y *Betta fish* 2023) coincidían por etiquetas genéricas (`"crispr"`, `"freshwater"`), no por demostrar *tracrRNA* integrado. Sin embargo, al leer la ficha sí aparece una limitación interna crítica divulgada por Anthropic (`"refuting the conjecture unless that rule is set aside as badly framed"`), por lo que pasa a **ÁMBAR (`INTERNAL_STRESS_TEST_CAVEAT`)**.
4. **`CONJ-137` (Arqueas Asgard) y `CONJ-242` (*Patescibacteriota*) — Reclasificados de ROJO a ÁMBAR (`AGGREGATE_DATA_ONLY`):**
   - Sus bloques de datos describen conteos agregados (*«31 genomas representativos»*, *«10.944 genomas»*) sin enumerar IDs individuales por secuencia. Es un matiz de trazabilidad/reproducibilidad (revisión manual en **ÁMBAR**), no un error o falsedad probada.

---

## 3. Hallazgos Reales Que Sí Sobrevivieron a la Calibración V0.2

Una vez eliminados todos los falsos positivos, los avisos que permanecen en **ÁMBAR** son señales genuinas, trazables y verificadas por el subagente **`ScientificDoubleChecker`**:

### A. 1 Erratum real publicado entre 3.692 citas (`CITATION_ERRATUM`)
- **[`CONJ-013`](reports/dossiers/conj-013.html)** (*Importación de cofactor di-hierro en hidrogenasas bacterianas [FeFe]*): Crossref registra una **corrección/erratum oficial** sobre `doi:10.1039/c7ee00135e` (*Energy & Environmental Science*, 2017). El nuevo modelo de 4 severidades lo marca limpiamente como **`ÁMBAR · ERRATUM`** sin confundirlo con una retracción roja.

### B. 11 Conjeturas donde las propias pruebas de control internas de Anthropic señalan resultados débiles o negativos (`INTERNAL_STRESS_TEST_CAVEAT`)
El subagente verificó que **11 de 11 (100%)** corresponden a controles reales divulgados en las limitaciones de Anthropic (incluyendo 2 conjeturas actualmente en pruebas, `CONJ-175` y `CONJ-294`, que permanecen en ÁMBAR precisamente por ello):
- **`CONJ-287`** (CRISPR/Cas9): *«Solo un linaje superó la prueba estricta de homología que exigía dos, **refutando la conjetura** salvo que se descarte esa regla»*.
- **`CONJ-137`** (Arqueas Asgard): las reglas de predicción de péptidos **fallaron en 5/5 casos** con secuencias divergentes y el gen falta en los 2 únicos genomas cerrados.
- **`CONJ-233`** (MRI en sueño humano): todos los datos vienen de un solo escáner, pendiente residual `0,10 ± 0,11` y **sin efecto replicado en una cohorte externa de 61 personas**.
- **`CONJ-242`** (*Patescibacteriota*): enriquecimiento en tRNA (`2,6×`) por debajo del mínimo predicho (`3×`) y 63/107 arrays con solo 2 brazos.
- **`CONJ-313`** (Fagos T4-like): enriquecimiento **parcialmente circular**; una búsqueda sin patrón fijo no encontró ninguna señal compartida y la detección en viriones fue prácticamente aleatoria (`7/26` vs. `5,3` esperados).
- Además de **`CONJ-092`**, **`CONJ-101`**, **`CONJ-175`** (*en pruebas*), **`CONJ-234`**, **`CONJ-294`** (*en pruebas*, falló controles ciegos y Chai-1) y **`CONJ-312`**.

### C. 167 Preprints no revisados por pares citados (`VERIFIED_PREPRINT`)
El sistema etiqueta individualmente cada uno de los **167 preprints** (principalmente bioRxiv 2025–2026) con la insignia **`ÁMBAR · PREPRINT`** dentro de su dossier para que el revisor compruebe si ya existe versión revisada por pares.

### D. 248 / 270 Hipótesis son puramente *in silico* (91,9%) — Incluidas las 12 Humanas
Solo **20 conjeturas (7,4%)** alcanzan 🟢 **VERDE** (los 4 hallazgos con *wet-lab* preliminar de Anthropic —`CONJ-033` Eco29kI, `CONJ-031` FRIDGE, `CONJ-034` inteínas Polinton, `CONJ-032` Ebg— más 16 en pruebas activas sin alertas de control interno, incluyendo **`CONJ-293`** tras corregir un falso positivo de *prior art*). Las **12 conjeturas humanas** (`LINC03112`, `RNASEL`, `ADAR`, `MITD1`, `ERFAD`, `HSP70`, etc.) están en **ÁMBAR**: muestran gran potencial biomédico (con hasta **1.803** variantes ClinVar en `ADAR` y **213** en `RNASEL`), pero ninguna cuenta aún con validación experimental *wet-lab*.

---

## 4. Certificado del Subagente Independiente (`ScientificDoubleChecker`)

Antes de cerrar esta versión v0.2, un subagente independiente revisó los 270 registros JSON, `data/audit.db`, `verifier.py`, `scorer.py` y los HTML generados, confirmando:
- **Contigüidad `catalog_order` 1..270:** 100% intacta (0 huecos, 0 duplicados).
- **Resolución de citas:** 3.650 / 3.650 identificadores verificados (0 retracciones, 0 404s confirmados, 0 errores técnicos).
- **6 hallazgos técnicos corregidos antes del cierre final:** eliminación de caché v0.1 obsoleta (descubriendo el erratum real en `CONJ-013`), limpieza de 5 falsos positivos de *prior art* en borrador v0.2 (promoviendo `CONJ-293` a VERDE), limpieza de etiquetas HTML en títulos PubMed, manejo estructurado de timeouts en NCBI PMID/PMCID hacia `GRIS`, limpieza de `organism` y eliminación de triple render inicial en la interfaz web.
- **Verificación en navegador real:** 6/6 pruebas pasadas en `reports/index.html`, confirmando que el filtro por color se mantiene intacto al entrar a un dossier y pulsar **Atrás**.

---

## 5. Acceso Directo a los Entregables
- **Panel interactivo en vivo (GitHub Pages):** [https://papipablito7.github.io/claude-conjectures-auditor/](https://papipablito7.github.io/claude-conjectures-auditor/)
- **Panel local / GitHub Pages (`docs/`):** [`docs/index.html`](docs/index.html) | [`reports/index.html`](reports/index.html)
- **Base de datos SQLite completa:** [`data/audit.db`](data/audit.db)
- **Documentación y calibración:** [`README.md`](README.md) | [`README.es.md`](README.es.md)
