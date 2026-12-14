"""El RAG completo: buscar fragmentos y redactar la respuesta.

    from rag_dned.rag.embedders import crear_embedder
    from rag_dned.rag.pipeline import RAG

    rag = RAG(crear_embedder("jina"))        # o "doc2vec"
    rag.buscar("¿Puedo instalar Linux?")     # solo recuperación (no usa Groq)
    rag.responder("¿Puedo instalar Linux?")  # respuesta redactada + fuentes
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .almacen import INDICE_DIR, Fragmento, consultar
from .embedders import Embedder
from .generador import construir_mensajes, generar
from .hibrido import fusionar_rrf, puntuador_bm25, tokens_simples

SIN_RESULTADOS = "No encontré esa información en las directrices."


@dataclass
class Respuesta:
    texto: str
    fuentes: list[Fragmento]


class RAG:
    def __init__(
        self, embedder: Embedder, directorio: Path = INDICE_DIR, cliente=None, hibrido: bool = False,
        indice: Callable[[np.ndarray, int], list[Fragmento]] | None = None,
    ):
        self.embedder = embedder
        self.directorio = directorio
        self.cliente = cliente
        self.hibrido = hibrido
        self.indice = indice  # si no se da, se usa ChromaDB

    def buscar(self, consulta: str, k: int = 5) -> list[Fragmento]:
        """Los ``k`` fragmentos más parecidos a la consulta (lista vacía si no se puede buscar)."""
        if not consulta.strip():
            raise ValueError("La consulta está vacía")
        vector = self.embedder.consulta(consulta)
        if vector is None:
            return []
        if not self.hibrido:
            return self._semanticos(vector, k)
        # El corpus es pequeño: se traen todos los fragmentos y se reordenan con BM25.
        todos = self._semanticos(vector, sys.maxsize)
        bm25 = puntuador_bm25([tokens_simples(f"{f.titulo}. {f.texto}") for f in todos])
        fusion = fusionar_rrf(np.array([f.similitud for f in todos]), bm25(consulta))
        return [todos[i] for i in np.argsort(-fusion, kind="stable")[:k]]

    def _semanticos(self, vector: np.ndarray, k: int) -> list[Fragmento]:
        if self.indice is not None:
            return self.indice(vector, k)
        return consultar(self.embedder.nombre, vector, k, self.directorio)

    def responder(self, consulta: str, k: int = 5) -> Respuesta:
        """Respuesta redactada por el LLM a partir de los fragmentos recuperados."""
        fragmentos = self.buscar(consulta, k)
        if not fragmentos:
            return Respuesta(SIN_RESULTADOS, [])
        texto = generar(construir_mensajes(consulta, fragmentos), cliente=self.cliente)
        return Respuesta(texto, fragmentos)
