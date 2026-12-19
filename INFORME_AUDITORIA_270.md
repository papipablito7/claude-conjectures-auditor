# Auditoría Independiente de las 270 Conjeturas de Claude: Qué Funciona, Qué Falla y Qué Se Repite

**Fecha de auditoría:** Diciembre de 2026  
**Catálogo auditado:** Anthropic — *Claude Conjectures · Catalog I: Genome Gazing* (270/270 hipótesis biológicas)  
**Metodología:** Verificación determinista y reproducible mediante [Claude Conjectures Auditor](README.es.md) contra **PubMed (`Bio.Entrez`)**, **Europe PMC (incluyendo preprints)**, **Crossref**, **UniProtKB**, **NCBI Gene** y **ClinVar** (sin costes ni sesgos de LLM en el motor de puntuación).

---

## Resumen Ejecutivo: El Semáforo de las 270 Conjeturas

Al publicar sus 270 conjeturas biológicas (*"Scaling agentic discovery reveals anomalous biological phenomena"*), Anthropic reconoció abiertamente que algunas hipótesis resultarán falsas, otras podrían estar ya descritas en la literatura y los agentes de IA tienden a veces a tomar estudios previos demasiado al pie de la letra.

Para comprobar de forma trazable cuánto respaldo real existe detrás de esas 270 afirmaciones, hemos descargado las **270 fichas completas**, verificado sus **3.686 citas bibliográficas**, cruzado sus genes/proteínas contra bases de datos oficiales y buscado literatura independiente (*prior art* y posibles contradicciones).

| Indicador Global | Resultado (270 / 270) |
| :--- | :--- |
| **Conjeturas auditadas** | **270 / 270** (100% del catálogo; 8 capítulos, 10 grupos de organismos) |
| **Índice medio de evidencia y trazabilidad** | **83,7 / 100** (mediana: `83,3` · rango: `64,8 – 94,3`) |
| **🟢 VERDE — Alta trazabilidad y novedad sólida** | **22** (**8,1%**) |
| **🟡 AMARILLO — Revisión experta (*in silico* / evidencia parcial)** | **243** (**90,0%**) |
| **🔴 ROJO — Alerta de *prior art* o falta de anclaje trazable** | **5** (**1,9%**) |
| **Citas bibliográficas verificadas** | **3.631 / 3.644** DOIs/PMCIDs/PMIDs resueltos (**99,6%**) · **0 artículos retractados** |
| **Literatura independiente escaneada** | **594** artículos no citados por Anthropic en PubMed y Europe PMC |

### La gran sorpresa inicial (y la trampa real)
1. **Anthropic NO ha "alucinado" referencias científicas:** De las **3.686 citas** totales del catálogo, **0 corresponden a artículos retractados** y prácticamente el **100% de las citas indexadas existen realmente** (el 99,6% resolvió automáticamente; de las 13 que no resolvieron en Crossref/Europe PMC, **11 son DOIs reales de DataCite** —tesis doctorales de ETH Zurich/Imperial College y un dataset de Dryad— y solo 2 fueron fallos menores de resolución).
2. **El verdadero cuello de botella no son las citas falsas, sino el abismo *in silico* → *wet-lab*:** **9 de cada 10 conjeturas (90,0%) caen en AMARILLO** porque **248 de las 270 (91,9%)** descansan únicamente sobre reanálisis computacionales de archivos públicos sin validación experimental en laboratorio.
3. **Las 5 alertas ROJAS concentran exactamente los dos fallos estructurales que todo auditor científico debe vigilar:** falta de anclaje en registros biológicos estandarizados (4 casos) y solapamiento con literatura previa / pruebas internas que refutan la propia hipótesis (1 caso).

---

## Distribución por Capítulo y Grupo de Organismos

| Capítulo del Catálogo I (*Genome Gazing*) | Total | 🟢 Verde | 🟡 Amarillo | 🔴 Rojo |
| :--- | :---: | :---: | :---: | :---: |
| **Cap. I:** New nucleotides and genetic codes | 44 | 1 | 43 | 0 |
| **Cap. II:** Nature's gene editors | 60 | 5 | 54 | **1** |
| **Cap. III:** Novelties and oddities in splicing | 43 | 2 | 41 | 0 |
| **Cap. IV:** Extensions of the central dogma | 3 | 0 | 3 | 0 |
| **Cap. V:** Genome rearrangement and chromosome biology | 33 | 4 | 29 | 0 |
| **Cap. VI:** Mobile DNA and gene transfer | 33 | 3 | 28 | **2** |
| **Cap. VII:** Origins of cellular complexity | 33 | 5 | 27 | **1** |
| **Cap. VIII:** Animal and human biology | 21 | 2 | 18 | **1** |

Por grupo de organismos, **Bacterias** (69; 6V / 61A / 2R), **Protistas y algas** (47; 2V / 45A / 0R), **Invertebrados** (42; 8V / 34A / 0R) y **Fagos** (38; 1V / 36A / 1R) concentran el 73% del catálogo. En **Humanos** hay **12 conjeturas**: **0 en verde, 11 en amarillo y 1 en rojo**.

---

## Autopsia Forense de los 5 Resultados en ROJO (Qué Falla y Qué Se Repite)

Las 5 conjeturas marcadas en 🔴 **ROJO** no son errores aleatorios: se dividen en **dos patrones claros** y, al abrir cada dossier y cruzar las alertas automáticas con las pruebas de validación internas, revelan debilidades científicas profundas.

| ID | Título resumido | Organismo | Puntuación | Disparador Rojo | Fallo de fondo detectado en auditoría |
| :--- | :--- | :--- | :---: | :--- | :--- |
| **`CONJ-287`** | Repeticiones CRISPR largas con *tracrRNA* integrado para guiar Cas9 | Bacterias | **64,8** *(mínimo del catálogo)* | `PRIOR_ART_DUPLICATION` | Solapamiento con literatura CRISPR/Cas9 + **su propia prueba de homología más estricta refutó la conjetura**. |
| **`CONJ-137`** | Proteínas de repetición en arqueas Asgard que reconocerían péptidos vecinos | Arqueas | **66,8** | `UNGROUNDED_ENTITY` | Sin accesiones en UniProt/NCBI/RefSeq + ausente en los 2 únicos genomas cerrados + **reglas de predicción fallaron en 5/5 casos divergentes**. |
| **`CONJ-242`** | Elementos genéticos en tándem sin recombinasa en *Patescibacteriota* | Bacterias | **66,8** | `UNGROUNDED_ENTITY` | Sin anclaje en BBDD estándar + 63/107 arrays tienen el mínimo de 2 brazos (explicable por *slippage*/RecA) + enriquecimiento por debajo del umbral predicho (2,6× vs. 3×). |
| **`CONJ-313`** | Miles de familias proteicas en fagos T4-like con señales N-terminales de empaquetado | Fagos | **66,8** | `UNGROUNDED_ENTITY` | Sin anclaje en BBDD estándar + **sesgo circular en el patrón de búsqueda** + detección en proteomas de viriones casi indistinguible del azar (7/26 vs. 5,3 esperados). |
| **`CONJ-233`** | Campos magnéticos neuronales desplazando la fase de resonancia magnética (MRI) en sueño humano | Humanos | **67,8** | `UNGROUNDED_ENTITY` | Única conjetura humana en rojo: hipótesis biofísica de neuroimagen (no genómica), basada en **un solo escáner**, con pendiente residual `0,10 ± 0,11` y **no replicada en una cohorte externa de 61 personas**. |

### Análisis detallado caso por caso

#### 1. `CONJ-287` (64,8/100) — La puntuación más baja de todo el catálogo: solapamiento literario + autorrefutación interna
- **Hipótesis:** Que ciertas repeticiones CRISPR bacterianas inusualmente largas contengan un *tracrRNA* integrado para guiar a `Cas9` en un solo ARN autosuficiente ([dossier completo](reports/dossiers/conj-287.html)).
- **Qué disparó el rojo:** Nuestro escáner independiente marcó `PRIOR_ART_DUPLICATION` al cruzar `Cas9` con literatura CRISPR/ARN-guiada (`PMID: 37380027`, *Nature* 2023; `PMID: 37545763`, *Frontiers in Genome Editing* 2023). Con honestidad metodológica conviene aclarar que esos dos *hits* léxicos automáticos son coincidencias amplias de `Cas9`/CRISPR y no pruebas directas del mecanismo de *tracrRNA* embebido —lo que ilustra por qué el revisor humano debe inspeccionar siempre las alertas automáticas—.
- **Lo realmente grave al auditar la ficha:** Las propias pruebas de control documentadas en la ficha debilitan drásticamente la hipótesis:
  - *«Solo un linaje superó una prueba más estricta de homología que exigía dos, **refutando la conjetura** salvo que esa regla se descarte por mal formulada»*.
  - Otro linaje con repeticiones largas (256 nt) sí codifica un *tracrRNA* separado, lo que pesa en contra del modelo autosuficiente.
  - Tres predicciones derivadas de estos loci fallaron y en 28 moléculas del linaje D la transcripción rebasó los terminadores predichos.

#### 2. `CONJ-137`, `CONJ-242` y `CONJ-313` (66,8/100 cada una) — El patrón repetitivo de la "materia oscura metagenómica sin anclaje"
Estas tres conjeturas repiten exactamente el mismo patrón estructural:
1. **Ausencia de anclaje trazable en bases de datos primarias (`UNGROUNDED_ENTITY`):** Ninguna de las tres resuelve a una entrada curada en UniProtKB, NCBI Gene ni cita accesiones estándar (RefSeq/GenBank/SRA/BioProject/PDB/Ensembl) en sus bloques de datos, dificultando enormemente que un laboratorio externo verifique exactamente qué secuencias concretas se analizaron.
2. **Evidencia computacional frágil o circular al bajar al detalle:**
   - En **`CONJ-137`** (*Arqueas Asgard*, [dossier](reports/dossiers/conj-137.html)): el gen de la proteína de repetición **ni siquiera aparece en los dos únicos genomas cerrados** de la familia (*Heimdallarchaeum*), y las reglas para predecir qué péptido reconoce la proteína **fallaron en los 5 casos de prueba** con secuencias divergentes.
   - En **`CONJ-242`** (*Patescibacteriota*, [dossier](reports/dossiers/conj-242.html)): en los genomas de validación (*held-back*), **63 de los 107 arreglos en tándem tienen solo 2 brazos** (explicables por recombinación ordinaria mediada por RecA o *replication slippage*), y la asociación con genes de tRNA (`2,6×`) quedó por debajo del umbral mínimo de `3×` fijado por la propia hipótesis.
   - En **`CONJ-313`** (*Fagos T4-like*, [dossier](reports/dossiers/conj-313.html)): el enriquecimiento de las supuestas señales N-terminales resultó ser **parcialmente circular** (el patrón de búsqueda exigía terminaciones de residuos pequeños; al quitar esa restricción sobre 13 genomas, desapareció la señal), y en cinco proteomas de viriones la detección de las proteínas predichas fue prácticamente aleatoria (**7 de 26 frente a 5,3 esperadas por azar**).

#### 3. `CONJ-233` (67,8/100) — La anomalía fuera de dominio (única conjetura humana en rojo)
- **Hipótesis:** Que los campos magnéticos generados por corrientes neuronales desplacen directamente la fase de imágenes de resonancia magnética (MRI) durante las ondas lentas del sueño humano ([dossier](reports/dossiers/conj-233.html)).
- **Por qué salta el rojo:** En un catálogo de bioinformática genómica (*Genome Gazing*), esta entrada es una hipótesis pura de **biofísica de neuroimagen** sin genes, proteínas ni accesiones moleculares. Además, sus propias limitaciones muestran que todos los datos proceden de **un único escáner y un único tipo de secuencia** (cero replicación multicéntrica), la pendiente frontal residual al ajustar por sustancia blanca cae a `0,10 ± 0,11` (indistinguible de cero), no descarta micro-movimientos sincronizados con las ondas lentas y **un análisis independiente no encontró el efecto en una cohorte externa de 61 personas**.

---

## Qué Se Repite en Todo el Catálogo: 5 Patrones Sistémicos

Al pasar de 4 casos a las 270 conjeturas emergen cinco patrones que explican el comportamiento real de la ciencia generada por agentes de IA:

1. **Dependencia masiva de reanálisis *in silico* (248 / 270 = 91,9%):** Solo **4 conjeturas (1,5%)** tienen validación *wet-lab* preliminar publicada por Anthropic y otras **18 (6,7%)** están en fase de pruebas (`being_tested`). En las 248 restantes, las limitaciones se repiten con insistencia: *«la co-localización génica / covariación / perfiles de ribosoma / lecturas de RNA-seq no demuestran función biológica»* y riesgo de artefactos técnicos (cambio de molde en retrotranscripción, ligación post-lisis, contaminación o decaimiento pseudogénico).
2. **Solapamientos reales con literatura recentísima (incluso de 2026):** Aunque la mayoría del catálogo es genuinamente novedoso, el escaneo independiente en PubMed y Europe PMC detectó alertas valiosas en amarillo (`PARTIAL_PRIOR_ART`):
   - **`CONJ-276`** (*guías ARN VIPR*, 79,8/100, [dossier](reports/dossiers/conj-276.html)): solapa directamente con un artículo publicado en ***Science* (2026)** (`PMID: 42752133`, `doi:10.1126/science.aei0498`, *"A noncontiguous code for RNA-guided DNA recognition at the origin of CRISPR-Cas"*).
   - **`CONJ-140`** (*fusiones RT–Cas1 insertando genes completos*, 75,2/100, [dossier](reports/dossiers/conj-140.html)): solapa con literatura previa sobre transposones Cas1 / *casposons* (`PMID: 25180049`, *Mobile DNA* 2014).
3. **Un único punto ciego repetido en las citas (9 de los 13 DOIs no resueltos son la misma tesis):** Nueve conjeturas distintas del Capítulo I (código genético: `CONJ-042`, `086`, `118`, `132`, `182`, `191`, `193`, `277`, `291`) dependen de la misma tesis doctoral de ETH Zurich (`doi:10.3929/ethz-b-000706553`, Rozhoňová 2024), registrada en DataCite en lugar de Crossref/PubMed. Esto refleja un sesgo de concentración de fuente: varias hipótesis del catálogo comparten una misma referencia no revisada por pares como ancla conceptual.
4. **Calidad de citas sorprendentemente alta, pero sensible a higiene técnica:** Cero artículos retractados y cero referencias inventadas entre 3.686 citas. Sin embargo, 40 fichas contenían DOIs históricos de Elsevier con paréntesis codificados (`%28`/`%29`), que rompen pipelines automáticos si no se normalizan antes de consultar Crossref/Europe PMC.
5. **Las 12 conjeturas humanas tienen alta relevancia clínica potencial, pero ninguna está validada aún (0 Verdes / 11 Amarillos / 1 Rojo):** Genes como **`ADAR`** (`CONJ-304`, **1.803** registros en ClinVar, 1.568 patogénicos), **`RNASEL`** (`CONJ-026`, **213** registros ClinVar, 39 patogénicos), **`MITD1`** (`CONJ-322`, **177** registros ClinVar, 44 patogénicos) y **`LINC03112`** (`CONJ-025`, **113** registros ClinVar en región PAR1, proteína no caracterizada `A0AAV1H1H8` en UniProt) son candidatos de enorme interés biomédico, pero todos requieren ensayos *wet-lab* rigurosos (espectrometría de masas dirigida, knock-in CRISPR, controles de *spike-in* para descartar artefactos de secuenciación) antes de darlos por buenos.

---

## Los 22 Resultados en VERDE: Qué Tienen en Común (y Por Qué Tampoco Son "Verdad Probada")

Los **22 resultados en 🟢 VERDE (8,1%)** corresponden exactamente a las **4 conjeturas con apoyo experimental preliminar de Anthropic** más las **18 que están siendo testadas activamente**, todas con 100% de citas verificadas, anclaje sólido en BBDD y sin alertas de contradicción ni *prior art* duplicado:

1. **`CONJ-033` (94,3/100):** Corales pétreos con homólogos catalíticamente activos de la enzima de restricción bacteriana `Eco29kI` ([dossier](reports/dossiers/conj-033.html)).
2. **`CONJ-294` (90,1/100):** Proteínas de copépodos con espaciado especular de cisteínas formando horquillas β excepcionalmente largas (*en pruebas*, [dossier](reports/dossiers/conj-294.html)).
3. **`CONJ-031` (89,8/100):** **FRIDGE**, familia de nucleasas fágicas guiadas por dos ARN de 5 nt que cortan ADN en sitios de 8 pb ([dossier](reports/dossiers/conj-031.html)).
4. **`CONJ-034` (89,8/100):** Inteínas auto-splicing en genomas animales que se transfieren entre polimerasas de transposones Polinton ([dossier](reports/dossiers/conj-034.html)).
5. **`CONJ-032` (87,4/100):** Solución al misterio de 50 años de la enzima **`Ebg`** de *E. coli* (sustrato propuesto: galactosil-hidroxilisina de colágeno, [dossier](reports/dossiers/conj-032.html)).

**Matiz clave de *Regulatory Affairs*:** Incluso en el **VERDE** más alto (`CONJ-033`, 94,3/100), la auditoría de limitaciones recuerda que las proteínas ensayadas estaban **sin purificar** y uno de los mutantes supuestamente inactivos (*Astreopora*) siguió cortando ADN fágico; y en **`CONJ-032` (Ebg)** el resultado preliminar proviene de una **única corrida sin réplicas ni tiempo cero (`t=0`)** a concentración alta (10 mM) identificada solo por cromatografía en capa fina (TLC). Por eso, en nuestro semáforo, **VERDE no significa "demostrado"**: significa **alta trazabilidad y candidato prioritario para replicación independiente en laboratorio**.

---

## Conclusiones para la Comunidad Científica y de IA

1. **La auditoría automática reproducible funciona y escala:** Auditar las 270 conjeturas y 3.686 citas de forma trazable tomó menos de **5 minutos** usando solo APIs científicas públicas gratuitas, generando 270 dossieres auditables línea por línea.
2. **El catálogo de Anthropic es bibliográficamente serio, pero experimentalmente embrionario:** Con 0 retracciones y >99,6% de citas verificables, no estamos ante "alucinaciones bibliográficas", sino ante un **catálogo masivo de hipótesis *in silico* (91,9%)** donde el filtro real será la replicación *wet-lab* independiente y el descarte de artefactos bioinformáticos.
3. **El enfoque híbrido (reglas deterministas + lectura experta) es insustituible:** Las reglas automáticas filtraron en segundos los 5 casos más frágiles del catálogo (`CONJ-287`, `137`, `242`, `313`, `233`) y la colisión con un *Science* de 2026 (`CONJ-276`), pero la lectura experta del dossier es lo que separa un falso positivo léxico de una refutación interna real.

---

### Recursos Abiertos y Reproducibilidad
- **Panel interactivo con las 270 conjeturas (filtros + exportación CSV):** [`reports/index.html`](reports/index.html)
- **Base de datos SQLite completa con las 270 auditorías:** [`data/audit.db`](data/audit.db)
- **Código fuente y guía de reproducción:** [`README.md`](README.md) (English) | [`README.es.md`](README.es.md) (Español)
