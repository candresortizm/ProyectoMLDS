"""Transformación del texto limpio en las representaciones que usan los modelos.

* **Fragmentos (chunks) por sección**: la unidad de búsqueda. Una línea corta
  y casi toda en mayúsculas (``DEFINICIÓN``, ``LINEAMIENTOS``…) se toma como
  título de sección. El texto del fragmento se deja sin normalizar para los
  modelos semánticos (embeddings).
* **Tokens léxicos**: para TF-IDF, BM25 y bolsa de palabras: minúsculas, sin
  números ni signos, sin *stopwords* y lematizado con spaCy
  (``es_core_news_sm``). Si spaCy o el modelo no están instalados se usa la
  tokenización simple sin lemas.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

# Palabras que aparecen en todas las directrices y no distinguen documentos.
STOPWORDS_DOMINIO = {
    "directriz", "tecnica", "técnica", "universidad", "nacional", "colombia",
    "direccion", "dirección", "sede", "sedes", "dned",
}

TITULO_SIN_SECCION = "PREÁMBULO"


# --- Fragmentado por secciones -------------------------------------------------

def es_titulo_seccion(linea: str, longitud_max: int = 60) -> bool:
    """Una línea es título de sección si es corta y casi toda está en mayúsculas."""
    linea = linea.strip()
    if not linea or len(linea) > longitud_max:
        return False
    # Al menos una palabra de 4+ letras: descarta siglas y basura del OCR ("Y Y Y", "USB").
    if not re.search(r"[A-ZÁÉÍÓÚÑ]{4,}", linea) or re.fullmatch(r"(\w)\1+", linea):
        return False
    letras = [c for c in linea if c.isalpha()]
    return sum(c.isupper() for c in letras) / len(letras) >= 0.9


def dividir_en_ventanas(texto: str, max_palabras: int = 200, solape: int = 1) -> list[str]:
    """Parte un texto largo en ventanas de hasta ``max_palabras``, por líneas.

    Las ventanas comparten ``solape`` líneas para no cortar ideas por la mitad.
    """
    lineas = [l for l in texto.split("\n") if l.strip()]
    ventanas, actual = [], []
    for linea in lineas:
        if actual and len(" ".join(actual + [linea]).split()) > max_palabras:
            ventanas.append("\n".join(actual))
            actual = actual[-solape:] if solape else []
        actual.append(linea)
    if actual:
        ventanas.append("\n".join(actual))
    return ventanas


def fragmentar_por_secciones(
    texto: str, min_caracteres: int = 30, max_palabras: int | None = 200
) -> list[dict]:
    """Divide el texto en ``[{"titulo_seccion", "texto"}]``.

    Los fragmentos con menos de ``min_caracteres`` (vacíos tras la limpieza) se
    descartan; el texto antes del primer título queda como ``PREÁMBULO``. Las
    secciones de más de ``max_palabras`` se parten en ventanas.
    """
    fragmentos, titulo, buffer = [], TITULO_SIN_SECCION, []

    def cerrar():
        contenido = "\n".join(buffer).strip()
        if len(contenido) < min_caracteres:
            return
        partes = dividir_en_ventanas(contenido, max_palabras) if max_palabras else [contenido]
        for parte in partes:
            fragmentos.append({"titulo_seccion": titulo, "texto": parte})

    for linea in texto.split("\n"):
        if es_titulo_seccion(linea):
            cerrar()
            titulo, buffer = linea.strip(), []
        else:
            buffer.append(linea)
    cerrar()
    return fragmentos


def unir_lineas(texto: str) -> str:
    """Convierte los saltos de línea del PDF en espacios (texto corrido)."""
    return re.sub(r"\s*\n\s*", " ", texto).strip()


# --- Normalización para modelos léxicos --------------------------------------

def normalizar(texto: str, quitar_tildes: bool = False) -> str:
    """Minúsculas, sin números ni signos de puntuación."""
    texto = unicodedata.normalize("NFKC", texto).lower()
    if quitar_tildes:
        texto = "".join(
            c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
        )
    texto = re.sub(r"\d+", " ", texto)
    texto = re.sub(r"[^a-záéíóúñü\s]", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def tokenizar(texto: str) -> list[str]:
    """Tokenización por palabras."""
    return re.findall(r"[a-záéíóúñü]+", texto)


@lru_cache(maxsize=1)
def stopwords_es() -> frozenset[str]:
    """Stopwords en español de spaCy (no requiere descargar el modelo)."""
    try:
        from spacy.lang.es.stop_words import STOP_WORDS
    except ImportError:
        STOP_WORDS = {
            "de", "la", "que", "el", "en", "y", "a", "los", "del", "se", "las", "por", "un",
            "para", "con", "no", "una", "su", "al", "lo", "como", "más", "o", "sus", "este",
            "esta", "ser", "son", "entre", "cuando", "sin", "sobre", "también", "ya", "si",
            "les", "le", "estos", "estas", "otros", "otras", "dicho", "dichos", "cual",
        }
    return frozenset(STOP_WORDS) | STOPWORDS_DOMINIO


@lru_cache(maxsize=1)
def cargar_spacy():
    """Modelo de spaCy en español.

    Falla si no está instalado, en lugar de seguir sin lemas: los fragmentos y
    las consultas deben transformarse igual, o la búsqueda léxica no coincide.
    """
    try:
        import spacy

        return spacy.load("es_core_news_sm", disable=["ner", "parser"])
    except (ImportError, OSError) as error:
        raise RuntimeError(
            "Falta spaCy o el modelo es_core_news_sm. Instale el extra 'nlp' "
            "(uv sync --extra nlp) o use lematizar=False / --sin-lemas."
        ) from error


def filtrar(tokens: list[str], min_len: int = 3) -> list[str]:
    """Quita stopwords y palabras muy cortas (restos del OCR)."""
    stop = stopwords_es()
    return [t for t in tokens if len(t) >= min_len and t not in stop]


def tokens_lexicos(texto: str, lematizar: bool = True) -> list[str]:
    """Tokens para los modelos léxicos (TF-IDF, BM25, bolsa de palabras).

    Se usa igual para los fragmentos del corpus y para las consultas.
    """
    if not lematizar:
        return filtrar(tokenizar(normalizar(texto)))
    # spaCy lematiza mejor con mayúsculas y tildes, por eso se normaliza después.
    lemas = [t.lemma_ for t in cargar_spacy()(unir_lineas(texto)) if t.is_alpha]
    return filtrar(tokenizar(normalizar(" ".join(lemas))))
