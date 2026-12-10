"""Modelo de embeddings seleccionado para la búsqueda semántica."""

from .embeddings import (
    MAX_SEQ_LENGTH,
    MIN_TOKENS,
    NOMBRE_MODELO,
    cargar_modelo,
    dispositivo_disponible,
    generar_embeddings,
    preparar_chunks,
)

__all__ = [
    "MAX_SEQ_LENGTH",
    "MIN_TOKENS",
    "NOMBRE_MODELO",
    "cargar_modelo",
    "dispositivo_disponible",
    "generar_embeddings",
    "preparar_chunks",
]
