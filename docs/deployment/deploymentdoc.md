# Despliegue de modelos

## Infraestructura

- **Nombre del modelo:** `multilingual-e5-small` (ONNX cuantizado) para buscar; `openai/gpt-oss-20b` en Groq para redactar. La elección se justifica en [`model_report.md`](../modeling/model_report.md).
- **Plataforma de despliegue:** Streamlit Community Cloud (gratuita).
- **Requisitos técnicos:** Python 3.12, CPU y las bibliotecas fijadas en [`app/requirements.txt`](../../app/requirements.txt). No usa `torch`, ChromaDB ni OCR.
- **Requisitos de seguridad:** cada usuario puede escribir su clave de Groq en la app (se usa solo en su sesión) o quien publica puede configurar una en los *secrets* de Streamlit; nunca va en el repositorio. Las preguntas se envían a Groq: no deben incluir datos personales. La app es pública y no tiene autenticación: si se configura una clave en los *secrets*, cualquier visitante consume su cuota.
- **Diagrama de arquitectura:**

```mermaid
flowchart LR
    U[Usuario] --> A[App Streamlit]
    A -->|pregunta| E[e5-small ONNX]
    E --> I[Índice en memoria<br/>app/datos]
    I -->|fragmentos| A
    A -->|pregunta y fragmentos| G[Groq]
    G -->|respuesta| A
    H[Hugging Face] -.descarga al arrancar.-> E
```

### Peso medido

Medido en Windows con un entorno limpio de Python 3.12. En Linux puede variar.

| Recurso | Tamaño |
| --- | --- |
| Dependencias instaladas | 364 MB |
| Modelo y tokenizador (descarga al arrancar) | ~135 MB |
| Datos del repositorio (`app/datos/`) | < 0,5 MB |
| Memoria de la app en ejecución | 489 MB (pico 508 MB) |

## Código de despliegue

- **Archivo principal:** `app/streamlit_app.py`.
- **Rutas de acceso a los archivos:**
  - `app/requirements.txt`: dependencias. Al estar junto a la app, Streamlit lo usa en lugar del `uv.lock` de la raíz.
  - `app/datos/`: fragmentos con el enlace a su PDF y sus vectores.
  - `.streamlit/config.toml`: configuración de la interfaz.
  - `src/rag_dned/`: código de búsqueda y redacción.
- **Variables de entorno:** `GROQ_API_KEY` (opcional: clave compartida para redactar respuestas) y `GROQ_MODEL` (opcional).

## Documentación del despliegue

- **Instrucciones de instalación:**
  1. Subir los cambios a la rama `main` del repositorio.
  2. En <https://share.streamlit.io>, iniciar sesión con GitHub y elegir *Create app* → *Deploy a public app from GitHub*.
  3. Indicar el repositorio `candresortizm/ProyectoMLDS`, la rama `main` y el archivo `app/streamlit_app.py`.
  4. En *Advanced settings*, elegir Python 3.12 y, si se quiere una clave compartida, pegar en *Secrets*: `GROQ_API_KEY = "su_clave"` (se crea en <https://console.groq.com>).
  5. *Deploy*.
- **Instrucciones de configuración:** la clave se cambia en *Settings → Secrets* de la app.
- **Instrucciones de uso:** escribir la pregunta o elegir un ejemplo. En la barra lateral se elige *Solo búsqueda* o *Búsqueda + respuesta con IA* (con la clave de Groq). Cada respuesta trae sus fuentes con el enlace al PDF oficial. En la barra lateral se ajusta el número de fragmentos, se activa la búsqueda híbrida y se inicia una conversación nueva. En local: `uv run --extra app streamlit run app/streamlit_app.py`.
- **Instrucciones de mantenimiento:** si cambian las directrices, correr adquisición y preprocesamiento, luego `uv run python scripts/deployment/preparar_datos.py`, y subir `app/datos/`. Las apps gratuitas se suspenden tras un tiempo sin visitas y se reactivan al abrirlas.
