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
