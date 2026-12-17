# Informe de salida

## Resumen Ejecutivo

El proyecto construyó un sistema de búsqueda semántica con generación de respuestas (RAG) sobre las 25 Directrices Técnicas de la Dirección Nacional de Estrategia Digital (DNED) de la Universidad Nacional de Colombia. El problema de negocio era que las dependencias no encontraban la información de las directrices, publicadas como PDF escaneados, y la DNED recibía consultas repetitivas cuya respuesta ya estaba escrita.

El sistema digitaliza las directrices con OCR, las divide en 142 fragmentos y, ante una pregunta en lenguaje natural, recupera la directriz y los fragmentos que la responden; opcionalmente, un modelo de lenguaje redacta la respuesta citando la directriz de origen. El modelo final, **multilingual-e5-small** en ONNX cuantizado, pone la directriz correcta en el primer lugar en el 86 % de 50 consultas de prueba y entre las tres primeras en el 96 %, con ~490 MB de memoria. Está desplegado como aplicación web pública y gratuita en Streamlit Community Cloud: <https://proyectomlds-nydbacahtd6y4mkqccuc5k.streamlit.app/>.

## Resultados del proyecto

### Entregables por etapa

| Etapa (TDSP) | Entregables | Logros principales |
| --- | --- | --- |
| Entendimiento del negocio | [`project_charter.md`](../business_understanding/project_charter.md) | Problema, objetivos, alcance, criterios de éxito y cronograma. |
| Adquisición y entendimiento de los datos | `scripts/data_acquisition/`, [`data_definition.md`](../data/data_definition.md), [`data_dictionary.md`](../data/data_dictionary.md), [`data_summary.md`](../data/data_summary.md), `scripts/eda/eda.ipynb` | Descarga automatizada de los 25 PDF (88 páginas) con hash SHA-256 y OCR en español del 100 % de los documentos. El EDA encontró que ~29 % del texto es un preámbulo repetido y errores sistemáticos del OCR. |
| Preparación de los datos | `scripts/preprocessing/`, `src/rag_dned/preprocessing/` | Limpieza del OCR, eliminación del preámbulo, tratamiento de faltantes (re-OCR e imputación de títulos) y fragmentado por secciones: 25 documentos sin faltantes de texto ni de título y 142 fragmentos útiles. |
| Modelamiento | `scripts/training/modelamiento.ipynb`, [`baseline_models.md`](../modeling/baseline_models.md), [`model_report.md`](../modeling/model_report.md) | Baseline Doc2Vec, Jina v2 es, MiniLM y e5-small, comparados con BM25 sobre 50 consultas etiquetadas; anteponer el título de la directriz a cada fragmento mejoró a todos los modelos. |
| Evaluación | `scripts/evaluation/`, `tests/` | Recall@k, MRR, nDCG y HR@k a nivel de directriz y de fragmento, pruebas de McNemar y 39 pruebas automáticas. |
| Despliegue | `app/`, [`deploymentdoc.md`](../deployment/deploymentdoc.md) | App en Streamlit con búsqueda en memoria, redacción opcional con Groq, fuentes enlazadas al PDF oficial y redespliegue automático desde GitHub. |

### Evaluación del modelo final y comparación con el modelo base

Evaluación oficial (`scripts/evaluation/main.py`, 50 consultas, una literal y una parafraseada por directriz):

| Modelo | HR@1 | HR@3 | MRR | Memoria pico |
| --- | --- | --- | --- | --- |
| Doc2Vec (baseline) | 0,46 | 0,68 | 0,610 | 385 MB |
| BM25 (referencia léxica) | 0,74 | 0,86 | 0,808 | — |
| MiniLM (ONNX) | 0,74 | 0,92 | 0,829 | 490 MB |
| Jina v2 es | 0,80 | 0,96 | 0,885 | 4050 MB |
| **e5-small (ONNX, final)** | **0,86** | **0,96** | **0,906** | **489 MB** |

* e5-small supera con claridad al baseline: +40 puntos en HR@1 (McNemar, p < 0,001). En las consultas parafraseadas, que son las que escriben los usuarios reales, pasa de 0,28 a 0,72 en HR@1.
* Frente a Jina y BM25 la ventaja no es estadísticamente significativa con 50 consultas (p = 0,38 y 0,07), pero e5-small iguala o supera a ambos usando ocho veces menos memoria que Jina, lo que permitió desplegarlo gratis.
* Los errores que quedan son, casi siempre, confusiones entre directrices del mismo tema (Windows 3/13, licencias 2/18, equipos 21/25), y la respuesta correcta queda en segundo o tercer lugar.

### Cumplimiento de los criterios de éxito del charter

| Criterio | Resultado | Estado |
| --- | --- | --- |
| 100 % de las directrices convertidas a texto de forma reproducible | 25 de 25 con scripts y versiones fijadas (`uv.lock`) | Cumplido |
| El sistema semántico supera a la referencia léxica | e5-small supera a BM25 en todas las métricas (HR@1 0,86 frente a 0,74; MRR 0,906 frente a 0,808), aunque sin significancia estadística con 50 consultas | Cumplido parcialmente |
| La directriz correcta entre los 3 primeros para la mayoría de las consultas | HR@3 = 0,96 | Cumplido |
| Respuestas en pocos segundos y citando la directriz | Búsqueda en ~10 ms; la redacción con Groq tarda unos segundos y se instruye a citar "Directriz No. X"; cada respuesta muestra sus fuentes | Cumplido |
| Interfaz de interacción (API o gráfica) | App web pública en Streamlit y uso por terminal (`scripts/rag/preguntar.py`) | Cumplido |

### Relevancia para el negocio

Una persona de cualquier dependencia puede preguntar, por ejemplo, *"¿Puedo instalar Linux en los equipos de la universidad?"* y obtener en segundos la directriz aplicable, el fragmento que la responde y el enlace al PDF oficial, sin conocer de antemano qué directriz buscar. Esto ataca directamente la causa de las consultas repetitivas a la DNED: la dificultad de encontrar la información, no su ausencia.

## Lecciones aprendidas

**Desafíos y obstáculos**

* **Documentos escaneados.** Los 25 PDF requerían OCR, que introdujo errores sistemáticos ("Tl" por "TI", palabras partidas por guion, tablas con columnas mezcladas). La regla inicial para detectar documentos escaneados usaba el promedio de caracteres por página y dejaba sin OCR el cuerpo de la No. 13; se cambió para evaluar cada página por separado.
* **Texto repetido.** El preámbulo institucional común ocupaba ~29 % del corpus (hasta 66 % en algunas directrices) y hacía que fragmentos de directrices distintas se parecieran; hubo que quitarlo antes de indexar.
* **Recursos del despliegue.** El mejor modelo inicial (Jina) necesitaba ~4 GB de memoria y `torch`, inviable en un servicio gratuito. Esto obligó a evaluar modelos ligeros en ONNX.
* **Reproducibilidad entre equipos.** Con los mismos textos, los vectores del modelo cuantizado varían ligeramente según el procesador y el OCR según la versión de Tesseract, lo que cambia unas pocas consultas (HR@1 de e5-small entre 0,82 y 0,88 según el equipo).

**Sobre los datos, el modelamiento y la implementación**

* En un corpus pequeño (142 fragmentos), un modelo entrenado desde cero como Doc2Vec no aprende significado: funciona como una coincidencia de palabras y falla con las paráfrasis. Los modelos preentrenados son la opción adecuada.
* Detalles de configuración pesan tanto como el modelo: anteponer el título de la directriz a cada fragmento subió el HR@1 de Doc2Vec de 0,40 a 0,52 y el de Jina de 0,74 a 0,80, y los prefijos `query:`/`passage:` de e5 son parte de su buen desempeño.
* Con 50 consultas, cada consulta vale 2 puntos de HR; las diferencias pequeñas entre modelos deben validarse con pruebas como McNemar antes de concluir.
* Para un corpus de este tamaño no hace falta una base de datos vectorial en producción: un producto de matrices en memoria responde en milisegundos y simplifica el despliegue. ChromaDB se mantuvo para el uso local.
* Usar el mismo paquete (`rag_dned`) para generar el índice y para atender las consultas garantiza que la app y la evaluación sean coherentes.

**Ajustes frente al plan del charter**

* La búsqueda léxica de referencia fue BM25; no se implementó TF-IDF.
* Los experimentos se registraron en notebooks, scripts y resultados versionados en `scripts/evaluation/resultados/`, en lugar de MLflow.
* Los temas por documento se exploraron con nubes de palabras en lugar de LDA.

**Recomendaciones para futuros proyectos**

* Construir el conjunto de consultas de evaluación al inicio, con preguntas de usuarios reales, y separar las consultas usadas para ajustar la configuración de las usadas para reportar resultados.
* Fijar desde el principio las versiones de las dependencias, de los modelos (revisión de Hugging Face) y del entorno donde se generan los datos.
* Considerar las restricciones del despliegue (memoria, costo, dependencias) al elegir el modelo, no solo las métricas.

## Impacto del proyecto

**Impacto en el negocio**

* Acceso centralizado a las 25 directrices mediante preguntas en lenguaje natural, con la directriz correcta entre los tres primeros resultados en el 96 % de las consultas de prueba.
* Potencial reducción de las consultas repetitivas por correo y teléfono a la DNED, al permitir que las dependencias encuentren por sí mismas los requisitos que aplican a sus procesos.
* Costo de operación nulo: la app usa servicios gratuitos (Streamlit Community Cloud, Hugging Face y la capa gratuita de Groq) y funciona sin clave en modo solo búsqueda.

**Áreas de mejora y oportunidades**

* Validar el sistema con preguntas reales de las dependencias y registrar las consultas para monitorear el desempeño en uso.
* Evaluar con varias directrices relevantes por consulta y con anotación del fragmento exacto que responde.
* Automatizar la actualización del corpus cuando la DNED publique nuevas directrices.
* Reducir las confusiones entre directrices del mismo tema (por ejemplo, con búsqueda híbrida cuando haya siglas o nombres exactos, o con un reordenador).
* Agregar autenticación si se configura una clave compartida de Groq, para controlar el consumo de cuota.
* Extender el alcance a otras normas de la Universidad (resoluciones, acuerdos, circulares).

## Conclusiones

* El proyecto cumplió su objetivo: un sistema de búsqueda semántica que responde preguntas en lenguaje natural sobre las Directrices Técnicas de la DNED, citando la fuente, desplegado y accesible públicamente.
* multilingual-e5-small fue el mejor modelo: HR@1 = 0,86, HR@3 = 0,96 y MRR = 0,906, con recursos que permiten desplegarlo gratis. Supera con claridad al baseline Doc2Vec y, en las cifras, a la búsqueda léxica BM25.
* Todo el flujo es reproducible: código y documentación versionados en GitHub con una rama y un pull request por fase, dependencias fijadas con `uv.lock`, modelos con revisión fijada y datos regenerables con scripts.
* La principal recomendación es validar con usuarios reales antes de ampliar el alcance: las métricas actuales vienen de consultas redactadas por el equipo y son optimistas.

## Agradecimientos

* Al equipo de trabajo, Miguel Alejandro Bermúdez Claros, Camilo Andrés Ortiz Morales y José Ricardo Cepeda Cepeda, por el trabajo conjunto en cada fase del proyecto.
* A los docentes del Programa de Formación en Machine Learning y Data Science de la Universidad Nacional de Colombia, por la orientación metodológica.
* A la Dirección Nacional de Estrategia Digital (DNED), cuyas directrices públicas fueron la fuente de datos del proyecto.
* El proyecto no contó con patrocinadores ni financiación externa; se desarrolló con herramientas gratuitas y de código abierto.
