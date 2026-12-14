"""Índice en memoria (el que usa la app en la nube, sin ChromaDB)."""

from __future__ import annotations

import numpy as np

from rag_dned.rag.memoria import IndiceMemoria
from rag_dned.rag.pipeline import RAG


def test_devuelve_los_mas_similares_en_orden(chunks_prueba):
    indice = IndiceMemoria(chunks_prueba, np.eye(4, dtype=np.float32))
    fuentes = indice(np.array([0.1, 0.9, 0.5, 0.0]), 2)

    assert [f.chunk_id for f in fuentes] == ["Directriz_1#1", "Directriz_2#0"]
    assert fuentes[0].similitud == np.float32(0.9)
    assert fuentes[0].titulo == "Servicio de telefonía"


def test_el_rag_funciona_sin_chroma(chunks_prueba, embedder_falso, cliente_falso):
    rag = RAG(embedder_falso, cliente=cliente_falso, indice=IndiceMemoria(*embedder_falso.corpus()))
    respuesta = rag.responder("x", k=2)

    assert respuesta.texto == "respuesta"
    assert respuesta.fuentes[0].chunk_id == "Directriz_1#0"
