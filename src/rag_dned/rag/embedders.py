"""Interfaz común de los modelos de embeddings que puede usar el RAG.

Para agregar otro modelo basta con escribir una clase que cumpla ``Embedder``
y registrarla en ``EMBEDDERS``. Cada clase carga su modelo solo cuando se usa,
para no ocupar memoria con los que no se eligieron.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[3]
CHUNKS_CSV = RAIZ / "data" / "processed" / "chunks.csv"
EMBEDDINGS_DIR = RAIZ / "data" / "embeddings"


class Embedder(Protocol):
    nombre: str

    def corpus(self) -> tuple[pd.DataFrame, np.ndarray]:
        """Chunks y sus vectores normalizados (la fila ``i`` corresponde al chunk ``i``)."""

    def consulta(self, texto: str) -> np.ndarray | None:
        """Vector normalizado de la consulta, o ``None`` si el modelo no puede representarla."""


class EmbedderJina:
    """Jina v2 español: usa los vectores que genera ``scripts/training/main.py``."""

    nombre = "jina"

    def __init__(self, embeddings_dir: Path = EMBEDDINGS_DIR):
        self.embeddings_dir = Path(embeddings_dir)
        self._modelo = None

    def corpus(self) -> tuple[pd.DataFrame, np.ndarray]:
        ruta_vectores = self.embeddings_dir / "embeddings.npy"
        if not ruta_vectores.exists():
            raise FileNotFoundError(
                f"No existe {ruta_vectores}. Ejecute primero: uv run python scripts/training/main.py"
            )
        return pd.read_csv(self.embeddings_dir / "chunks.csv"), np.load(ruta_vectores)

    def consulta(self, texto: str) -> np.ndarray:
        from rag_dned.models import cargar_modelo, generar_embeddings

        if self._modelo is None:
            self._modelo = cargar_modelo()
        return generar_embeddings(self._modelo, [texto])[0]


class EmbedderDoc2Vec:
    """Doc2Vec propio: usa el modelo que genera ``scripts/training/train_doc2vec.py``."""

    nombre = "doc2vec"

    def __init__(self, ruta_modelo: Path | None = None, chunks_csv: Path = CHUNKS_CSV):
        self.ruta_modelo = ruta_modelo
        self.chunks_csv = Path(chunks_csv)
        self._modelo = None

    def _cargar(self):
        if self._modelo is None:
            from gensim.models.doc2vec import Doc2Vec

            from rag_dned.models.doc2vec import RUTA_MODELO

            ruta = Path(self.ruta_modelo or RUTA_MODELO)
            if not ruta.exists():
                raise FileNotFoundError(
                    f"No existe {ruta}. Ejecute primero: uv run python scripts/training/train_doc2vec.py"
                )
            self._modelo = Doc2Vec.load(str(ruta))
        return self._modelo

    def corpus(self) -> tuple[pd.DataFrame, np.ndarray]:
        from rag_dned.models import preparar_chunks
        from rag_dned.models.doc2vec import matriz_chunks

        modelo = self._cargar()
        chunks = preparar_chunks(pd.read_csv(self.chunks_csv))
        return chunks, matriz_chunks(modelo, chunks["chunk_id"].tolist())

    def consulta(self, texto: str) -> np.ndarray | None:
        from rag_dned.models.doc2vec import vectorizar_consulta

        return vectorizar_consulta(self._cargar(), texto)


class EmbedderMiniLM:
    """MiniLM multilingüe en ONNX: ligero, calcula los vectores al pedir el corpus."""

    nombre = "minilm"

    def __init__(self, chunks_csv: Path = CHUNKS_CSV):
        self.chunks_csv = Path(chunks_csv)
        self._modelo = None

    def _cargar(self):
        if self._modelo is None:
            from rag_dned.models.minilm import MiniLM

            self._modelo = MiniLM()
        return self._modelo

    def corpus(self) -> tuple[pd.DataFrame, np.ndarray]:
        from rag_dned.models.minilm import vectorizar_chunks

        return vectorizar_chunks(self._cargar(), pd.read_csv(self.chunks_csv))

    def consulta(self, texto: str) -> np.ndarray:
        return self._cargar().codificar_consulta(texto)


class EmbedderE5(EmbedderMiniLM):
    """multilingual-e5-small en ONNX: el modelo ligero por defecto."""

    nombre = "e5"

    def _cargar(self):
        if self._modelo is None:
            from rag_dned.models.e5 import E5Small

            self._modelo = E5Small()
        return self._modelo


EMBEDDERS: dict[str, type] = {
    clase.nombre: clase for clase in (EmbedderDoc2Vec, EmbedderJina, EmbedderMiniLM, EmbedderE5)
}


def crear_embedder(nombre: str) -> Embedder:
    if nombre not in EMBEDDERS:
        raise ValueError(f"Modelo desconocido: {nombre!r}. Válidos: {', '.join(EMBEDDERS)}")
    return EMBEDDERS[nombre]()
