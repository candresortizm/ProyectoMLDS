"""El RAG completo: buscar fragmentos y redactar la respuesta.

    from rag_dned.rag.embedders import crear_embedder
    from rag_dned.rag.pipeline import RAG

    rag = RAG(crear_embedder("jina"))        # o "doc2vec"
    rag.buscar("¿Puedo instalar Linux?")     # solo recuperación (no usa Groq)
    rag.responder("¿Puedo instalar Linux?")  # respuesta redactada + fuentes
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .almacen import INDICE_DIR, Fragmento, consultar
from .embedders import Embedder
from .generador import construir_mensajes, generar

SIN_RESULTADOS = "No encontré esa información en las directrices."


@dataclass
class Respuesta:
    texto: str
    fuentes: list[Fragmento]


class RAG:
    def __init__(self, embedder: Embedder, directorio: Path = INDICE_DIR, cliente=None):
        self.embedder = embedder
        self.directorio = directorio
        self.cliente = cliente

    def buscar(self, consulta: str, k: int = 5) -> list[Fragmento]:
        """Los ``k`` fragmentos más parecidos a la consulta (lista vacía si no se puede buscar)."""
        if not consulta.strip():
            raise ValueError("La consulta está vacía")
        vector = self.embedder.consulta(consulta)
        if vector is None:
            return []
        return consultar(self.embedder.nombre, vector, k, self.directorio)

    def responder(self, consulta: str, k: int = 5) -> Respuesta:
        """Respuesta redactada por el LLM a partir de los fragmentos recuperados."""
        fragmentos = self.buscar(consulta, k)
        if not fragmentos:
            return Respuesta(SIN_RESULTADOS, [])
        texto = generar(construir_mensajes(consulta, fragmentos), cliente=self.cliente)
        return Respuesta(texto, fragmentos)
