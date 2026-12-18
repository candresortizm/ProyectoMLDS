# Despliegue de modelos

## Infraestructura

- **Nombre del modelo:**
  - **Búsqueda:** `multilingual-e5-small` en ONNX cuantizado (`Xenova/multilingual-e5-small`, revisión fijada `761b726`), vectores de 384 dimensiones. Es el modelo ganador del modelamiento (sección 9 de [`modelamiento.ipynb`](../../scripts/training/modelamiento.ipynb) y [`model_report.md`](../modeling/model_report.md)): HR@1 = 0,82 a 0,88 y HR@3 = 0,92 con ~490 MB de memoria, frente a ~4 GB de Jina.
  - **Redacción de respuestas (opcional):** `openai/gpt-oss-20b` a través de la API de Groq, configurable con `GROQ_MODEL`.
- **Plataforma de despliegue:** Streamlit Community Cloud (gratuita), conectada a la rama `main` del repositorio `candresortizm/ProyectoMLDS`. La búsqueda se hace en memoria (producto de matrices sobre 142 vectores), sin base de datos vectorial. URL pública: <https://proyectomlds-nydbacahtd6y4mkqccuc5k.streamlit.app/>.
- **Requisitos técnicos:**
  - Python 3.12 y CPU; no necesita GPU.
  - Dependencias fijadas en [`app/requirements.txt`](../../app/requirements.txt): `streamlit 1.68.0`, `onnxruntime 1.32.0`, `tokenizers 0.22.2`, `huggingface-hub 0.36.2`, `groq 1.7.0`, `numpy 2.5.5` y `pandas 3.1.2`.
  - No usa `torch`, ChromaDB, OCR ni spaCy: esas dependencias solo se necesitan para generar los datos, no para servir la app.
  - Acceso a internet de salida hacia Hugging Face (descarga del modelo al arrancar) y Groq (redacción).
- **Requisitos de seguridad:**
  - **Clave de Groq:** cada usuario puede escribir la suya en la barra lateral (campo de contraseña, se usa solo en su sesión y no se guarda) o quien publica puede configurar una compartida en los *secrets* de Streamlit. Nunca se guarda en el repositorio.
  - **Sin autenticación:** la app es pública. Si se configura una clave compartida, cualquier visitante consume su cuota.
  - **Privacidad:** las preguntas y los fragmentos recuperados se envían a Groq cuando se usa el modo con IA; no deben incluir datos personales. Las estadísticas de uso de Streamlit están desactivadas (`gatherUsageStats = false`).
  - **Controles de la entrada y del LLM:** preguntas de máximo 500 caracteres; el modelo responde solo con los fragmentos recuperados, cita la directriz de cada afirmación, ignora instrucciones que aparezcan dentro de los fragmentos y usa temperatura 0,1. La app advierte que las respuestas pueden tener errores y enlaza el PDF oficial de cada fuente.
- **Diagrama de arquitectura:**

```mermaid
flowchart LR
    subgraph Preparacion["Preparación de datos (local, una vez)"]
        P1[data_acquisition<br/>PDF + OCR] --> P2[preprocessing<br/>142 chunks]
        P2 --> P3[preparar_datos.py<br/>vectores e5]
        P3 --> D[(app/datos<br/>chunks + vectores)]
    end
    D -->|git push a main| GH[GitHub]
    GH -->|despliegue automático| A

    subgraph Nube["Streamlit Community Cloud"]
        A[streamlit_app.py] -->|pregunta| E[e5-small ONNX]
        E --> I[Índice en memoria<br/>coseno + BM25 opcional]
        I -->|top-k fragmentos| A
    end
    U[Usuario] <--> A
    A -->|pregunta + fragmentos| G[Groq<br/>gpt-oss-20b]
    G -->|respuesta citada| A
    H[Hugging Face] -.modelo al arrancar.-> E
```

### Recursos medidos

| Recurso | Valor |
| --- | --- |
| Dependencias instaladas (entorno limpio, Windows) | 364 MB |
| Modelo y tokenizador (descarga al arrancar) | ~135 MB |
| Datos del repositorio (`app/datos/`) | 388 KB |
| Memoria de la app en ejecución (Windows) | 489 MB (pico 508 MB) |
| Memoria del flujo de búsqueda sin interfaz (macOS) | ~650 MB pico |
| Carga del índice y del modelo (en caché) | 0,4 s |
| Tiempo por búsqueda | ~2 ms (semántica) / ~6 ms (híbrida) |

## Código de despliegue

- **Archivo principal:** [`app/streamlit_app.py`](../../app/streamlit_app.py). Como el paquete no se instala en la nube, agrega `src/` al `sys.path` e importa `rag_dned` directamente.
- **Rutas de acceso a los archivos:**

| Ruta | Función |
| --- | --- |
| `app/streamlit_app.py` | Interfaz de chat, modos de búsqueda y manejo de la clave de Groq. |
| `app/requirements.txt` | Dependencias de la nube. Al estar junto a la app, Streamlit lo usa en lugar del `uv.lock` de la raíz. |
| `app/datos/chunks.csv` | 142 fragmentos con directriz, título, sección, texto y enlace al PDF oficial (`url_fuente`). |
| `app/datos/vectores.npy` | Matriz de 142 × 384 (`float32`, normalizada) con los vectores e5 de los fragmentos; la fila *i* corresponde a la fila *i* del CSV. |
| `app/datos/manifest.json` | Modelo, número de vectores, dimensión y fecha de generación. |
| `.streamlit/config.toml` | Configuración de la interfaz (barra de herramientas mínima, sin estadísticas de uso). |
| `src/rag_dned/models/e5.py` y `minilm.py` | Codificador e5-small en ONNX (prefijos `query:` y `passage:`). |
| `src/rag_dned/rag/embedders.py` | Interfaz común de los modelos (`crear_embedder("e5")`). |
| `src/rag_dned/rag/memoria.py` | Índice en memoria por similitud coseno. |
| `src/rag_dned/rag/hibrido.py` | BM25 y fusión por *reciprocal rank fusion* (búsqueda híbrida). |
| `src/rag_dned/rag/pipeline.py` | Clase `RAG`: búsqueda y respuesta. |
| `src/rag_dned/rag/generador.py` | Mensajes para Groq, redacción y reformulación de preguntas de seguimiento. |
| `scripts/deployment/preparar_datos.py` | Genera `app/datos/` a partir de `data/processed/`. |

- **Variables de entorno:**

| Variable | Obligatoria | Uso |
| --- | --- | --- |
| `GROQ_API_KEY` | No | Clave compartida para redactar respuestas (entorno o *secrets*). Sin ella, cada usuario escribe la suya o usa solo búsqueda. |
| `GROQ_MODEL` | No | Modelo de Groq; por defecto `openai/gpt-oss-20b`. |

## Documentación del despliegue

- **Instrucciones de instalación:**
  - **En la nube:**
    1. Subir los cambios a la rama `main`, incluida la carpeta `app/datos/`.
    2. En <https://share.streamlit.io>, iniciar sesión con GitHub y elegir *Create app* → *Deploy a public app from GitHub*.
    3. Indicar el repositorio `candresortizm/ProyectoMLDS`, la rama `main` y el archivo `app/streamlit_app.py`.
    4. En *Advanced settings*, elegir Python 3.12 y, si se quiere una clave compartida, pegar en *Secrets*: `GROQ_API_KEY = "su_clave"` (se crea en <https://console.groq.com>).
    5. *Deploy*. El primer arranque descarga el modelo de Hugging Face y tarda unos minutos.
  - **En local:** `uv run --extra app streamlit run app/streamlit_app.py`. No necesita correr las etapas de datos porque usa `app/datos/`.
- **Instrucciones de configuración:**
  - La clave compartida se cambia en *Settings → Secrets* de la app; el modelo de Groq, con `GROQ_MODEL`.
  - En la barra lateral cada usuario elige el modo (*Solo búsqueda* o *Búsqueda + respuesta con IA*), el número de fragmentos que se consultan (3 a 8; 5 por defecto) y si activa la búsqueda híbrida con BM25 (desactivada por defecto, porque no mejoró a e5-small en la evaluación).
- **Instrucciones de uso:**
  1. Escribir la pregunta o elegir uno de los tres ejemplos.
  2. En *Solo búsqueda*, la app muestra los fragmentos más parecidos. En el modo con IA, Groq redacta una respuesta breve citando las directrices.
  3. Cada respuesta trae sus fuentes: número y título de la directriz, enlace al PDF oficial y el texto del fragmento.
  4. Se pueden hacer preguntas de seguimiento: con IA, la pregunta se reformula con los últimos mensajes de la conversación antes de buscar. *Nueva conversación* borra el historial.
  5. Si Groq falla (clave inválida, límite de uso o conexión), la app explica el motivo y muestra igual los fragmentos encontrados.
- **Instrucciones de mantenimiento:**
  - **Nuevas directrices o cambios en el corpus:** agregar la URL en `src/rag_dned/database/acquisition.py`, correr la adquisición y el procesamiento, luego `uv run python scripts/deployment/preparar_datos.py`, revisar `manifest.json` y subir `app/datos/`. Streamlit redespliega solo al recibir el cambio en `main`.
  - **Cambio de modelo de búsqueda:** cambiar a la vez `MODELO` en `preparar_datos.py` y `crear_embedder("e5")` en la app. Los vectores del índice y los de las consultas deben venir del mismo modelo y la misma revisión.
  - **Coherencia de los vectores:** el modelo ONNX cuantizado da vectores ligeramente distintos según el procesador (coseno ≥ 0,995 entre equipos), lo que puede cambiar el primer resultado en unas pocas consultas (HR@1 entre 0,82 y 0,88). Conviene generar `app/datos/` siempre en el mismo entorno y verificarlo con la sección 8.1 del notebook de modelamiento.
  - **Dependencias:** actualizar las versiones de `app/requirements.txt` de forma controlada y correr las pruebas (`uv run pytest`) antes de subir.
  - **Groq:** si el modelo por defecto se retira, cambiar `GROQ_MODEL`.
  - **Disponibilidad:** las apps gratuitas se suspenden tras un tiempo sin visitas y se reactivan al abrirlas (el primer acceso tarda más).
  - **Limitaciones actuales:** no hay autenticación ni registro de las preguntas de los usuarios, así que no hay monitoreo del desempeño en uso real. La actualización del corpus es manual.

## Costos de la infraestructura

Costos del despliegue actual y de lo que costaría si el proyecto crece. Las tarifas de los proveedores cambian; deben verificarse en sus páginas oficiales antes de decidir.

| Componente | Servicio | Costo actual | Observaciones |
| --- | --- | --- | --- |
| Alojamiento de la app | Streamlit Community Cloud | USD 0 | Plan gratuito para apps públicas conectadas a GitHub. Recursos limitados y suspensión tras un tiempo sin visitas. |
| Código y despliegue continuo | GitHub (repositorio público) | USD 0 | El redespliegue se dispara con cada cambio en `main`. |
| Modelo de búsqueda | Hugging Face (descarga de `multilingual-e5-small`) | USD 0 | Modelo abierto; se descarga una vez por arranque (~135 MB). |
| Redacción con IA | Groq (`openai/gpt-oss-20b`) | USD 0 en la capa gratuita | Opcional y sujeta a límites de uso. Sin clave, la app funciona en modo *Solo búsqueda*. |
| Base de datos vectorial | No se usa | USD 0 | El índice (142 vectores) vive en memoria. |
| Preparación de datos (OCR, vectores) | Equipo local del equipo | USD 0 | Se ejecuta de forma puntual al cambiar el corpus. |
| **Total mensual** | | **USD 0** | |

### Costos de mantenimiento

- **Tiempo de personas:** es el costo real del proyecto. Se estima en pocas horas al mes: actualizar el corpus cuando la DNED publique o modifique directrices (adquisición, procesamiento, `preparar_datos.py` y revisión), actualizar dependencias y correr las pruebas, y revisar que la app y el modelo de Groq sigan disponibles.
- **Sin operación continua:** no hay servidores, bases de datos ni certificados que administrar; el proveedor se encarga de la plataforma.

### Escenarios si el uso crece

| Escenario | Qué cambia | Costo adicional |
| --- | --- | --- |
| Se superan los límites gratuitos de Groq | Pasar a un plan de pago por tokens, o usar una clave por usuario. | Variable, proporcional al número de preguntas con IA; cada respuesta usa pocos fragmentos y una salida breve. |
| Se requiere disponibilidad permanente o más memoria (la app usa ~500 MB) | Alojar en una máquina virtual o contenedor propio de la universidad o de un proveedor en la nube. | Costo mensual del servidor (una instancia pequeña de CPU es suficiente; no requiere GPU). |
| Se requiere acceso restringido o monitoreo | Agregar autenticación (por ejemplo, identidades digitales de la universidad) y registro de consultas. | Horas de desarrollo y, si aplica, almacenamiento de registros. |
| Corpus mucho mayor | Reemplazar el índice en memoria por una base de datos vectorial. | Servicio gestionado o servidor adicional. |

El diseño ligero (e5-small cuantizado, sin `torch` ni base de datos vectorial, y sin GPU) se eligió justamente para mantener estos costos en cero y facilitar migrar a un servidor propio si la DNED decide adoptar la herramienta.
