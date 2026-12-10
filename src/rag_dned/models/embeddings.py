"""Embeddings de los chunks con el modelo seleccionado (Jina v2 español-inglés).

Reproduce la configuración ganadora de ``scripts/training/modelamiento.ipynb``:

1. Se descartan los chunks con menos de ``MIN_TOKENS`` tokens léxicos (restos del OCR).
2. A cada chunk se le antepone el título de su directriz: ``"<título>. <texto>"``.
   Así el fragmento conserva el contexto de su documento y se distinguen directrices
   con vocabulario casi idéntico (No. 2/18, No. 3/13).
3. Se codifica con ``jinaai/jina-embeddings-v2-base-es`` (768 dimensiones, secuencia
   máxima de 512 tokens) y los vectores se normalizan, de modo que la similitud
   coseno es el producto punto.

Las consultas deben codificarse con el mismo modelo y también normalizadas, pero
sin anteponer ningún título.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

NOMBRE_MODELO = "jinaai/jina-embeddings-v2-base-es"
MAX_SEQ_LENGTH = 512
MIN_TOKENS = 5


def preparar_chunks(chunks: pd.DataFrame, min_tokens: int = MIN_TOKENS) -> pd.DataFrame:
    """Filtra los chunks vacíos y agrega ``texto_modelo`` (título + texto del chunk)."""
    chunks = chunks[chunks["num_tokens"] >= min_tokens].reset_index(drop=True).copy()
    if chunks["titulo"].isna().any():
        faltantes = chunks.loc[chunks["titulo"].isna(), "documento"].unique().tolist()
        raise ValueError(f"Chunks sin título de directriz: {faltantes}")
    chunks["texto_modelo"] = chunks["titulo"] + ". " + chunks["texto"]
    return chunks


def dispositivo_disponible() -> str:
    """``cuda`` o ``mps`` si hay GPU disponible; si no, ``cpu``."""
    import torch

    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def cargar_modelo(nombre: str = NOMBRE_MODELO, dispositivo: str | None = None):
    """Carga el modelo de ``sentence-transformers`` (requiere el extra ``modelos``)."""
    from sentence_transformers import SentenceTransformer

    modelo = SentenceTransformer(
        nombre, trust_remote_code=True, device=dispositivo or dispositivo_disponible()
    )
    modelo.max_seq_length = MAX_SEQ_LENGTH
    return modelo


def generar_embeddings(modelo, textos: list[str], batch_size: int = 16) -> np.ndarray:
    """Vectores normalizados (``float32``, una fila por texto)."""
    return modelo.encode(
        textos,
        batch_size=batch_size,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    ).astype(np.float32)
