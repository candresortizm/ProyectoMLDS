"""Limpieza del texto de las Directrices Técnicas.

El texto que sale de la extracción (``data/raw/text``) trae artefactos del PDF y
del OCR. Esta etapa los corrige sin cambiar el contenido de la directriz:

1. ``corregir_grafia``: comillas y guiones tipográficos, errores típicos del OCR.
2. ``separar_encabezado``: separa el encabezado (PARA / DE / FECHA / ASUNTO) del
   cuerpo; del encabezado salen los metadatos (ver ``missing.extraer_metadatos``).
3. ``limpiar_texto``: quita pies de página, separadores de página, viñetas,
   URL y correos; une palabras cortadas con guion al final de línea.
4. ``quitar_lineas_repetidas``: quita las líneas que se repiten en la mayoría
   de documentos (el preámbulo común sobre el Acuerdo 316 de 2019).

El resultado conserva mayúsculas, tildes y saltos de línea, porque el
fragmentado por secciones y los modelos semánticos los necesitan. La
normalización agresiva (minúsculas, sin números, lemas) está en
``transformation.py`` y solo se usa para los modelos léxicos.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter

# Pies y encabezados de página que se repiten en cada hoja.
PIE_PAGINA = [
    r"^\(\+57 1\).*$",                                    # teléfonos
    r"^Bogotá D\.?C\.?,? Colombia\s*$",
    r"^\S+@unal\.edu\.co\s*$",
    r"^\[?\s*Página \d+ de \d+\s*\]?\s*$",
    r"^Elaboró:.*$",
    r"^\|?\s*Dirección Nacional de Estrategia Digital\s*$",
    r"^DIRECCIÓN NACIONAL DE ESTRATEGIA DIGITAL Y DEPENDENCIAS ADSCRITAS\s*$",
    r"^UNIVERSIDAD NACIONAL DE COLOMBIA\s*$",
]

SEPARADOR_PAGINA = r"^\s*-{3,}\s*$"

# Errores puntuales del OCR encontrados al revisar los textos.
CORRECCIONES = {
    r"\bTl\b": "TI",
    r"\(T\)": "(TI)",
    r"\btengan en cuento\b": "tengan en cuenta",
    r"\bse deben tener en cuento\b": "se deben tener en cuenta",
}

TIPOGRAFIA = str.maketrans(
    {"“": '"', "”": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "…": "...", " ": " "}
)


def corregir_grafia(texto: str) -> str:
    """Unifica la codificación Unicode, la tipografía y corrige errores del OCR."""
    texto = unicodedata.normalize("NFKC", texto).translate(TIPOGRAFIA)
    # Palabras cortadas al final de línea: "Co-\nlombia" -> "Colombia".
    texto = re.sub(r"(\w)-[ \t]*\n\s*(\w)", r"\1\2", texto)
    for mal, bien in CORRECCIONES.items():
        texto = re.sub(mal, bien, texto)
    return texto


def separar_encabezado(texto: str) -> tuple[str, str]:
    """Separa el encabezado del cuerpo de la directriz.

    El cuerpo empieza después de la línea ``ASUNTO:``. Si no aparece (documento
    sin formato estándar), todo el texto se toma como cuerpo.
    """
    match = re.search(r"^\s*ASUNTO:\s*$", texto, flags=re.MULTILINE)
    if match is None:
        return "", texto
    return texto[: match.start()], texto[match.end() :]


def limpiar_texto(texto: str) -> str:
    """Quita los artefactos del PDF y del OCR conservando el contenido."""
    texto = re.sub(SEPARADOR_PAGINA, "", texto, flags=re.MULTILINE)
    for patron in PIE_PAGINA:
        texto = re.sub(patron, "", texto, flags=re.MULTILINE | re.IGNORECASE)
    # Viñetas que el OCR lee como ". ", "* ", "• " al inicio de línea.
    texto = re.sub(r"^[ \t]*[\.\*\+•·-][ \t]+", "", texto, flags=re.MULTILINE)
    texto = re.sub(r"\S+@\S+|https?://\S+", " ", texto)
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"^ | $", "", texto, flags=re.MULTILINE)
    return re.sub(r"\n{2,}", "\n", texto).strip()


def lineas_repetidas(textos: list[str], proporcion: float = 0.5, min_caracteres: int = 15) -> set[str]:
    """Líneas que aparecen en al menos ``proporcion`` de los documentos.

    Son texto común a todas las directrices (preámbulo institucional), que no
    ayuda a distinguir un documento de otro en la búsqueda.
    """
    conteo = Counter()
    for texto in textos:
        conteo.update({l.strip() for l in texto.split("\n") if len(l.strip()) >= min_caracteres})
    minimo = max(2, int(proporcion * len(textos)))
    return {linea for linea, n in conteo.items() if n >= minimo}


def quitar_lineas_repetidas(texto: str, repetidas: set[str]) -> str:
    """Elimina del texto las líneas comunes detectadas con ``lineas_repetidas``."""
    return "\n".join(l for l in texto.split("\n") if l.strip() not in repetidas).strip()
