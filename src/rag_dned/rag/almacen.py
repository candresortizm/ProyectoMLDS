"""Base de datos vectorial (ChromaDB): una colección por modelo, con similitud coseno."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .embedders import RAIZ, Embedder

INDICE_DIR = RAIZ / "data" / "chroma"


@dataclass(frozen=True)
class Fragmento:
    """Un chunk recuperado y su similitud coseno con la consulta."""

    chunk_id: str
    num_directriz: int
    titulo: str
    titulo_seccion: str
    texto: str
    similitud: float


def _cliente(directorio: Path):
    import chromadb
    from chromadb.config import Settings

    return chromadb.PersistentClient(path=str(directorio), settings=Settings(anonymized_telemetry=False))


def _coleccion(nombre_modelo: str) -> str:
    return f"directrices_{nombre_modelo}"


def indexar(embedder: Embedder, directorio: Path = INDICE_DIR) -> int:
    """Crea desde cero la colección del modelo y devuelve cuántos fragmentos quedaron."""
    chunks, vectores = embedder.corpus()
    if len(chunks) != len(vectores):
        raise ValueError(f"Hay {len(chunks)} chunks y {len(vectores)} vectores; deben coincidir")

    cliente = _cliente(directorio)
    nombre = _coleccion(embedder.nombre)
    if nombre in [getattr(c, "name", c) for c in cliente.list_collections()]:
        cliente.delete_collection(nombre)
    coleccion = cliente.create_collection(
        nombre, metadata={"hnsw:space": "cosine"}, embedding_function=None
    )
    coleccion.add(
        ids=chunks["chunk_id"].tolist(),
        embeddings=vectores.tolist(),
        documents=chunks["texto"].tolist(),
        metadatas=[
            {"num_directriz": int(num), "titulo": titulo, "titulo_seccion": seccion}
            for num, titulo, seccion in zip(
                chunks["num_directriz"], chunks["titulo"], chunks["titulo_seccion"].fillna("")
            )
        ],
    )
    return coleccion.count()


def consultar(
    nombre_modelo: str, vector: np.ndarray, k: int, directorio: Path = INDICE_DIR
) -> list[Fragmento]:
    """Los ``k`` fragmentos más parecidos, del más al menos similar."""
    from chromadb.errors import NotFoundError

    try:
        coleccion = _cliente(directorio).get_collection(_coleccion(nombre_modelo), embedding_function=None)
    except NotFoundError as error:
        raise RuntimeError(
            f"No hay índice para el modelo {nombre_modelo!r}. "
            f"Ejecute primero: uv run python scripts/rag/indexar.py --modelo {nombre_modelo}"
        ) from error

    resultado = coleccion.query(
        query_embeddings=[np.asarray(vector).tolist()], n_results=min(k, coleccion.count())
    )
    return [
        Fragmento(
            chunk_id=chunk_id,
            num_directriz=metadatos["num_directriz"],
            titulo=metadatos["titulo"],
            titulo_seccion=metadatos["titulo_seccion"],
            texto=texto,
            similitud=1 - distancia,
        )
        for chunk_id, metadatos, texto, distancia in zip(
            resultado["ids"][0],
            resultado["metadatas"][0],
            resultado["documents"][0],
            resultado["distances"][0],
        )
    ]
