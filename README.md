# Team Data Science Project Template

Esta plantilla es una implementación de la plantilla de proyecto de Team Data Science Process que actualmente se utiliza en el "Programa de Formación en Machine Learning y Data Science" en la Universidad Nacional de Colombia.

Esta plantilla proporciona las siguientes carpetas y archivos:

* `src`: acá debe ir el código o implementación del proyecto en Python.
* `docs`: en esta carpeta se encuentran las plantillas de los documentos definidos en la metodología.
* `scripts`: esta carpeta debe contener los scripts/notebooks que se ejecutarán.
* `pyproject.toml`: archivo de definición del proyecto en Python.

## Proyecto: búsqueda semántica en las Directrices Técnicas de la DNED

Grupo 3: Miguel Alejandro Bermúdez Claros, Camilo Andrés Ortiz Morales y José Ricardo Cepeda Cepeda.

El marco del proyecto está en [`docs/business_understanding/project_charter.md`](docs/business_understanding/project_charter.md).

## Reproducibilidad: ejecución de extremo a extremo

### Requisitos

| Herramienta | Versión probada | Para qué |
| --- | --- | --- |
| Python | ≥ 3.10 (probado con 3.12.15) | Todo el proyecto |
| [uv](https://docs.astral.sh/uv/) | 0.13.1 | Instala las versiones exactas de `uv.lock` |
| Tesseract con idioma español (`spa`) | 5.5.5 | OCR de los PDF escaneados |
| Poppler (`pdftoppm`) | 26.11.0 | Convierte las páginas del PDF en imágenes |

Instalación de Tesseract y Poppler:

* **macOS:** `brew install tesseract tesseract-lang poppler`
* **Ubuntu / Colab:** `sudo apt-get install -y tesseract-ocr tesseract-ocr-spa poppler-utils`
* **Windows:** ver la nota de OCR en Windows al final de "Procesamiento de datos".

### Etapas (ejecutar en este orden, desde la raíz del repositorio)

```bash
# 0. Código y entorno: una sola vez, con todos los extras
git clone https://github.com/candresortizm/ProyectoMLDS.git
cd ProyectoMLDS
uv sync --extra ocr --extra nlp --extra eda --extra modelos

# 1. Adquisición: descarga los 25 PDF y extrae el texto con OCR
uv run python scripts/data_acquisition/main.py

# 2. Procesamiento: limpieza, faltantes y fragmentado en chunks
uv run python scripts/preprocessing/main.py --reextraer-ocr

# 3. Embeddings: codifica todos los chunks con el modelo seleccionado (Jina)
uv run python scripts/training/main.py

# 4. (Opcional) Reejecutar el notebook de modelamiento y sus métricas
uv run --with nbconvert jupyter nbconvert --to notebook --execute --inplace scripts/training/modelamiento.ipynb
```

Después de cada etapa se puede verificar que el resultado coincide con el esperado:

| Etapa | Salida | Resultado esperado |
| --- | --- | --- |
| 1. Adquisición | `data/raw/` | 25 PDF y 25 textos; `documentos.csv` con 25 filas, todas con `metodo_extraccion = ocr` |
| 2. Procesamiento | `data/processed/` | 25 documentos y 143 fragmentos; sin faltantes de texto ni de título (solo falta la fecha de la Directriz 22) |
| 3. Embeddings | `data/embeddings/` | 142 vectores de 768 dimensiones (se descarta 1 fragmento con menos de 5 tokens) |
| 4. Notebook | `scripts/training/modelamiento.ipynb` | HR@1 = 0,80 (Jina) y 0,52 (Doc2Vec); HR@3 = 0,96 y 0,74 |

### Notas para garantizar resultados idénticos

* **Versiones fijas:** `uv sync` instala exactamente las versiones de `uv.lock`. Con `pip install -e .` se instalan las versiones más recientes disponibles, que pueden dar resultados distintos.
* **Instalar todos los extras juntos:** `uv sync` deja instalados solo los extras que se le indican y desinstala los demás. Por eso, en el paso 0 se instalan todos de una vez.
* **`transformers` < 5:** el código del modelo de Jina no funciona con `transformers` 5; la restricción ya está en `pyproject.toml`.
* **Mismos PDF de origen:** los PDF se descargan del sitio de la DNED. `data/raw/documentos.csv` guarda el hash SHA-256 de cada uno, para comprobar que son los mismos archivos.
* **OCR:** otra versión de Tesseract puede leer el texto con pequeñas diferencias y cambiar el número de fragmentos. Las cifras de la tabla se obtuvieron con Tesseract 5.5.5.
* **Modelos con semilla fija:** Doc2Vec es determinista (semilla 42). Jina da los mismos vectores en el mismo tipo de hardware; entre CPU y GPU hay diferencias numéricas mínimas (del orden de 10⁻⁴) que no cambian los resultados de búsqueda.
* **Descarga del modelo:** la primera ejecución del paso 3 descarga `jinaai/jina-embeddings-v2-base-es` de Hugging Face (~600 MB). Se usa la última versión publicada del modelo.
* **Carpeta `data/`:** no se sube al repositorio (`.gitignore`). Cada integrante la genera con las etapas 1 a 3.

### Carga de datos

Las directrices son PDF escaneados, por lo que la extracción usa OCR (Tesseract en español).

**En Google Colab:**

```bash
!apt-get install -y -qq poppler-utils tesseract-ocr tesseract-ocr-spa
!git clone https://github.com/candresortizm/ProyectoMLDS.git
%cd ProyectoMLDS
!pip install -q -e ".[ocr]"
!python scripts/data_acquisition/main.py
```

**En local** (requiere [uv](https://docs.astral.sh/uv/), Tesseract y Poppler instalados):

```bash
uv sync --extra ocr
uv run python scripts/data_acquisition/main.py
```

o bien, con el uso de pip

```bash
pip install -q -e ".[ocr]"
python scripts/data_acquisition/main.py
```

El script descarga los 25 PDF en `data/raw/pdf/`, guarda el texto de cada directriz en `data/raw/text/` y los metadatos (URL, hash SHA-256, páginas, método de extracción) en `data/raw/documentos.csv`. Opciones: `--sin-ocr`, `--forzar-ocr`, `--sobrescribir`.

### Procesamiento de datos

Limpieza, manejo de valores faltantes y transformación del texto extraído (código en `src/rag_dned/preprocessing/`):

```bash
uv sync --extra ocr --extra nlp   # incluye el modelo es_core_news_sm
uv run python scripts/preprocessing/main.py --reextraer-ocr
```
o bien, con el uso de pip

```bash
pip install -q -e ".[ocr,nlp,eda]"
python scripts/preprocessing/main.py --reextraer-ocr
```

En Colab: `!pip install -q -e ".[ocr,nlp]"` y `!python scripts/preprocessing/main.py --reextraer-ocr`.

| Etapa | Qué hace | Módulo |
| --- | --- | --- |
| Limpieza | Unifica Unicode y tipografía, corrige errores del OCR, une palabras cortadas con guion, separa el encabezado (PARA/DE/FECHA/ASUNTO) del cuerpo, quita pies de página, viñetas, URL, correos y el preámbulo común a todas las directrices. | `cleaning.py` |
| Valores faltantes | Detecta documentos sin texto útil (PDF escaneado leído sin OCR) y los vuelve a extraer con OCR; si no se puede, los marca `texto_disponible = False` y los excluye. Extrae título y fecha del encabezado e imputa los títulos faltantes con la lista de referencia (`titulo_imputado`). Descarta fragmentos vacíos. | `missing.py` |
| Transformación | Fragmenta por títulos de sección (ventanas de ≤ 200 palabras) para los modelos semánticos y genera tokens normalizados, sin *stopwords* y lematizados (spaCy) para los modelos léxicos. | `transformation.py` |

Salidas en `data/processed/`: `documentos.csv` (uno por directriz, con texto limpio y conteos), `chunks.csv` (fragmentos con `texto` y `tokens`) y `faltantes.csv` (faltantes antes y después del tratamiento).

> **OCR en Windows:** si Tesseract no está en el `PATH` o no tiene el idioma español, agregue `C:\Program Files\Tesseract-OCR` al `PATH` y descargue [`spa.traineddata`](https://github.com/tesseract-ocr/tessdata/raw/main/spa.traineddata) en una carpeta apuntada por `TESSDATA_PREFIX`.

### Modelamiento y embeddings

En `scripts/training/modelamiento.ipynb` se comparan un baseline Doc2Vec y `jinaai/jina-embeddings-v2-base-es`. Jina obtiene el mejor desempeño (HR@1 = 0,80; HR@3 = 0,96), y la configuración elegida antepone a cada chunk el título de su directriz. El reporte del baseline está en [`docs/modeling/baseline_models.md`](docs/modeling/baseline_models.md).

Para generar los embeddings de todos los chunks con esa configuración (código en `src/rag_dned/models/`), con el entorno instalado como en "Reproducibilidad":

```bash
uv run python scripts/training/main.py
```

Opciones: `--dispositivo cpu|cuda|mps` (por defecto, el disponible) y `--batch-size` (por defecto 16).

Salidas en `data/embeddings/`, listas para cargar en una base de datos vectorial (la fila *i* de la matriz corresponde a la fila *i* del CSV):

* `embeddings.npy`: matriz de 142 × 768 (`float32`) con los vectores normalizados (similitud coseno = producto punto).
* `chunks.csv`: id único (`chunk_id`) y metadatos de cada vector: directriz, título, sección y texto.
* `manifest.json`: modelo, dimensión, métrica y fecha de generación.

Las consultas deben codificarse con el mismo modelo y normalizadas, sin anteponer título.

### RAG (preguntas y respuestas)

Busca en ChromaDB los fragmentos más parecidos a la pregunta y un LLM de [Groq](https://console.groq.com) redacta la respuesta citando las directrices (código en `src/rag_dned/rag/`). Se puede usar con varios modelos:

| Modelo | `--modelo` | Qué es | Memoria medida al buscar (CPU, Windows) |
| --- | --- | --- | --- |
| Doc2Vec | `doc2vec` | Entrenado por nosotros sobre las directrices | ~400 MB |
| Jina v2 es | `jina` | Preentrenado, mejor desempeño | ~1,6 GB (pico de ~3 GB al cargar) |

Requiere haber corrido las etapas 1 y 2 (adquisición y procesamiento).

```bash
uv sync --extra ocr --extra nlp --extra eda --extra modelos --extra rag --extra dev

uv run python scripts/training/train_doc2vec.py   # entrena Doc2Vec -> models/
uv run python scripts/training/main.py            # vectores de Jina -> data/embeddings/
uv run python scripts/rag/indexar.py              # carga ambos en ChromaDB -> data/chroma/
```

Para obtener respuestas redactadas, cree una clave en Groq y defínala como variable de entorno (no la guarde en el repositorio):

```bash
export GROQ_API_KEY="su_clave"          # Linux / macOS
$env:GROQ_API_KEY = "su_clave"          # Windows PowerShell
```

```bash
uv run python scripts/rag/preguntar.py "¿Puedo instalar Linux?"
uv run python scripts/rag/preguntar.py "¿Puedo instalar Linux?" --modelo doc2vec
uv run python scripts/rag/preguntar.py "¿Puedo instalar Linux?" --solo-buscar   # sin Groq
```

El modelo de Groq es `openai/gpt-oss-20b`; se puede cambiar con la variable `GROQ_MODEL`.

**e5-small** (`--modelo e5`, por defecto) es la opción recomendada para el despliegue: `multilingual-e5-small` en ONNX cuantizado, sin `torch`, ~490 MB de memoria pico. `minilm` es otra opción ligera. Ninguno necesita paso previo:

```bash
uv run python scripts/rag/indexar.py --modelo e5
uv run python scripts/rag/preguntar.py "¿Puedo instalar Linux?" --solo-buscar
uv run python scripts/rag/preguntar.py "¿Puedo instalar Linux?" --solo-buscar --hibrido   # con BM25
```

### Interfaz web (Streamlit)

```bash
uv run --extra app streamlit run app/streamlit_app.py
```

Usa los datos de `app/datos/`, así que no necesita las etapas anteriores. Para publicarla en la nube gratuita ver [`docs/deployment/deploymentdoc.md`](docs/deployment/deploymentdoc.md).

### Evaluación de la recuperación

```bash
uv run python scripts/evaluation/main.py   # BM25, Doc2Vec, MiniLM, e5, híbridos y Jina
```

Calcula Recall@k, MRR@k, nDCG@k y HR@k sobre 50 consultas. Requiere haber entrenado Doc2Vec y generado los vectores de Jina. Resultados y elección del modelo en [`docs/modeling/model_report.md`](docs/modeling/model_report.md).

**Para evaluar la recuperación** desde Python:

```python
from rag_dned.rag.embedders import crear_embedder
from rag_dned.rag.pipeline import RAG

rag = RAG(crear_embedder("doc2vec"))            # o "jina"
fragmentos = rag.buscar("su consulta", k=142)   # ordenados de más a menos similar
directrices = list(dict.fromkeys(f.num_directriz for f in fragmentos))  # ranking de directrices
```

Pruebas (no descargan modelos ni necesitan la clave): `uv run pytest`.

