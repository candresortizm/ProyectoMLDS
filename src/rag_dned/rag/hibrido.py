"""Búsqueda híbrida: BM25 (palabras) fusionado con la similitud del embedding.

El tokenizador es deliberadamente simple (sin spaCy) para que el despliegue siga
siendo ligero. La fusión es *reciprocal rank fusion* (Cormack et al., 2009), que
combina posiciones y no necesita ajustar pesos entre puntajes de escalas distintas.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Callable

import numpy as np

RRF_K = 60
LARGO_RAIZ = 6  # recortar las palabras une plurales y derivados

STOPWORDS = frozenset(
    "a al algo como con cual cuales cuando cuanto de del debe deben donde el ella en entre es "
    "esta este hay la las le les lo los mas me mi mis no nos o para pero por puedo que se ser si "
    "sin sobre son su sus tiene tengo un una unas uno unos y ya".split()
)


def tokens_simples(texto: str) -> list[str]:
    """Minúsculas, sin tildes ni *stopwords*, recortadas a ``LARGO_RAIZ`` letras."""
    sin_tildes = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return [p[:LARGO_RAIZ] for p in re.findall(r"[a-z0-9]+", sin_tildes) if p not in STOPWORDS]


def puntuador_bm25(
    documentos: list[list[str]],
    tokenizar: Callable[[str], list[str]] = tokens_simples,
    k1: float = 1.5,
    b: float = 0.75,
) -> Callable[[str], "np.ndarray | None"]:
    """BM25 (Okapi): devuelve consulta -> puntaje por documento, o ``None`` si nada coincide."""
    frecuencias = [Counter(doc) for doc in documentos]
    largos = np.array([len(doc) for doc in documentos], dtype=float)
    norma = k1 * (1 - b + b * largos / largos.mean())
    total = len(documentos)
    en_documentos = Counter(t for f in frecuencias for t in f)

    def puntuar(consulta: str):
        puntajes = np.zeros(total)
        for t in tokenizar(consulta):
            if t not in en_documentos:
                continue
            idf = np.log(1 + (total - en_documentos[t] + 0.5) / (en_documentos[t] + 0.5))
            tf = np.array([f[t] for f in frecuencias], dtype=float)
            puntajes += idf * tf * (k1 + 1) / (tf + norma)
        return puntajes if puntajes.any() else None

    return puntuar


def fusionar_rrf(semanticos: np.ndarray, lexicos: np.ndarray | None, k: int = RRF_K) -> np.ndarray:
    """Suma ``1 / (k + posición)``; BM25 solo aporta donde hay alguna palabra en común."""

    def reciproco(puntajes: np.ndarray) -> np.ndarray:
        posicion = np.argsort(np.argsort(-puntajes, kind="stable"), kind="stable") + 1
        return 1 / (k + posicion)

    fusion = reciproco(np.asarray(semanticos))
    if lexicos is not None:
        fusion = fusion + np.where(lexicos > 0, reciproco(lexicos), 0)
    return fusion
