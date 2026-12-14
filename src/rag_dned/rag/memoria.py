"""Búsqueda por coseno en memoria, sin ChromaDB.

Para el despliegue: con unos 140 fragmentos basta un producto de matrices, y se
evita instalar la base de datos vectorial en la nube.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .almacen import Fragmento


class IndiceMemoria:
    """``indice(vector, k)`` devuelve los ``k`` fragmentos más parecidos."""

    def __init__(self, chunks: pd.DataFrame, vectores: np.ndarray):
        if len(chunks) != len(vectores):
            raise ValueError(f"Hay {len(chunks)} chunks y {len(vectores)} vectores; deben coincidir")
        self.chunks = chunks.fillna({"titulo_seccion": ""}).to_dict("records")
        self.vectores = vectores

    def __call__(self, vector: np.ndarray, k: int) -> list[Fragmento]:
        similitudes = self.vectores @ vector
        return [
            Fragmento(
                chunk_id=self.chunks[i]["chunk_id"],
                num_directriz=int(self.chunks[i]["num_directriz"]),
                titulo=self.chunks[i]["titulo"],
                titulo_seccion=self.chunks[i]["titulo_seccion"],
                texto=self.chunks[i]["texto"],
                similitud=float(similitudes[i]),
            )
            for i in np.argsort(-similitudes, kind="stable")[:k]
        ]
