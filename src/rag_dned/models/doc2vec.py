"""Doc2Vec entrenado sobre los chunks de las directrices (PV-DBOW, ``gensim``).

Reproduce el modelo de la sección 5 de ``scripts/training/modelamiento.ipynb``:
a cada chunk se le anteponen los tokens del título de su directriz, y las
consultas se procesan con la misma función ``tokens_lexicos``.

El resultado es determinista. Gensim inicia el vector de cada consulta con
``hash()`` de Python, que cambia en cada sesión; aquí se reemplaza por
``zlib.crc32`` y se reinicia el generador aleatorio antes de cada consulta.

No se exporta desde ``rag_dned.models`` para no exigir ``gensim`` a quien solo
usa Jina.
"""

from __future__ import annotations

import zlib
from collections.abc import Callable
from pathlib import Path

import gensim.models.doc2vec as gensim_d2v
import numpy as np
import pandas as pd
from gensim.models.doc2vec import Doc2Vec, TaggedDocument
from gensim.models.keyedvectors import pseudorandom_weak_vector

from rag_dned.preprocessing import tokens_lexicos

from .embeddings import preparar_chunks

SEMILLA = 42
PARAMS_D2V = dict(
    vector_size=100, window=5, min_count=2, dm=0, dbow_words=1,
    epochs=200, negative=5, sample=0, seed=SEMILLA, workers=1,
)
EPOCAS_INFERENCIA = 400
REPETICIONES_INFERENCIA = 10
RUTA_MODELO = Path(__file__).resolve().parents[3] / "models" / "doc2vec_chunks.model"

Tokenizador = Callable[[str], list[str]]


def _vector_inicial_estable(size, seed_string=None, hashfxn=None):
    return pseudorandom_weak_vector(size, seed_string, hashfxn=lambda s: zlib.crc32(s.encode("utf-8")))


# A nivel de módulo para que también aplique a un modelo cargado de disco.
gensim_d2v.pseudorandom_weak_vector = _vector_inicial_estable


def preparar_tokens(chunks: pd.DataFrame, tokenizar: Tokenizador = tokens_lexicos) -> pd.DataFrame:
    """Filtra los chunks vacíos y agrega ``tokens_modelo`` (tokens del título + del chunk)."""
    chunks = preparar_chunks(chunks)
    titulos = {titulo: " ".join(tokenizar(titulo)) for titulo in chunks["titulo"].unique()}
    chunks["tokens_modelo"] = chunks["titulo"].map(titulos) + " " + chunks["tokens"].fillna("")
    return chunks


def entrenar_doc2vec(chunks: pd.DataFrame, **params) -> Doc2Vec:
    """Entrena sobre la salida de ``preparar_tokens``; cada vector se etiqueta con su ``chunk_id``."""
    corpus = [
        TaggedDocument(words=tokens.split(), tags=[chunk_id])
        for tokens, chunk_id in zip(chunks["tokens_modelo"], chunks["chunk_id"])
    ]
    return Doc2Vec(corpus, **{**PARAMS_D2V, **params})


def _normalizar(matriz: np.ndarray) -> np.ndarray:
    matriz = np.asarray(matriz, dtype=np.float32)
    return matriz / np.clip(np.linalg.norm(matriz, axis=-1, keepdims=True), 1e-12, None)


def matriz_chunks(modelo: Doc2Vec, chunk_ids: list[str]) -> np.ndarray:
    """Vectores normalizados de los chunks, en el orden de ``chunk_ids``."""
    return _normalizar(np.vstack([modelo.dv[chunk_id] for chunk_id in chunk_ids]))


def vectorizar_consulta(
    modelo: Doc2Vec, consulta: str, tokenizar: Tokenizador = tokens_lexicos
) -> np.ndarray | None:
    """Vector normalizado de la consulta; ``None`` si el modelo no conoce ninguna de sus palabras.

    Sin palabras conocidas, ``infer_vector`` devolvería un vector aleatorio.
    """
    tokens = tokenizar(consulta)
    if not any(token in modelo.wv for token in tokens):
        return None
    modelo.random = np.random.RandomState(SEMILLA)
    vectores = [
        modelo.infer_vector(tokens, epochs=EPOCAS_INFERENCIA) for _ in range(REPETICIONES_INFERENCIA)
    ]
    return _normalizar(np.mean(vectores, axis=0))
