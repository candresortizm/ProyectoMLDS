"""Datos y dobles de prueba compartidos. Ninguna prueba descarga modelos ni usa claves."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from rag_dned.rag.almacen import Fragmento


@pytest.fixture
def chunks_prueba() -> pd.DataFrame:
    """Cuatro fragmentos de dos directrices, con las columnas de data/processed/chunks.csv."""
    filas = [
        (1, 0, "Servicio de telefonía", "El servicio de telefonía institucional usa tecnología IP",
         "servicio telefonía institucional usar tecnología ip"),
        (1, 1, "Servicio de telefonía", "Las extensiones telefónicas se solicitan a la oficina",
         "extensión telefónico solicitar oficina sede nacional"),
        (2, 0, "Uso de software libre", "Se promueve el uso de software libre en los equipos",
         "promover uso software libre equipo universidad"),
        (2, 1, "Uso de software libre", "El software de código abierto requiere soporte",
         "software código abierto requerir soporte licencia"),
    ]
    return pd.DataFrame(
        [
            {
                "chunk_id": f"Directriz_{num}#{i}",
                "num_directriz": num,
                "documento": f"Directriz_{num}",
                "titulo": titulo,
                "titulo_seccion": "PREÁMBULO",
                "texto": texto,
                "tokens": tokens,
                "num_tokens": len(tokens.split()),
            }
            for num, i, titulo, texto, tokens in filas
        ]
    )


class EmbedderFalso:
    """Un vector unitario distinto por chunk; la consulta coincide con el primero."""

    nombre = "falso"

    def __init__(self, chunks: pd.DataFrame):
        self._chunks = chunks

    def corpus(self):
        return self._chunks, np.eye(len(self._chunks), dtype=np.float32)

    def consulta(self, texto: str):
        if texto == "desconocido":
            return None
        return np.eye(len(self._chunks), dtype=np.float32)[0]


@pytest.fixture
def embedder_falso(chunks_prueba) -> EmbedderFalso:
    return EmbedderFalso(chunks_prueba)


class ClienteFalso:
    """Imita ``groq.Groq().chat.completions.create`` y registra las llamadas."""

    def __init__(self, respuesta: str = "respuesta"):
        self.respuesta = respuesta
        self.llamadas = 0
        self.argumentos: dict = {}
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._crear))

    def _crear(self, **argumentos):
        self.llamadas += 1
        self.argumentos = argumentos
        mensaje = SimpleNamespace(content=self.respuesta)
        return SimpleNamespace(choices=[SimpleNamespace(message=mensaje)])


@pytest.fixture
def cliente_falso() -> ClienteFalso:
    return ClienteFalso()


@pytest.fixture
def fragmento() -> Fragmento:
    return Fragmento("Directriz_10#0", 10, "Uso de software libre", "PREÁMBULO",
                     "Se promueve el uso de software libre.", 0.9)
