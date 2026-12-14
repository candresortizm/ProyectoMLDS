"""Embeddings ligeros con MiniLM multilingüe en ONNX cuantizado (sin ``torch``).

Usa ``paraphrase-multilingual-MiniLM-L12-v2`` (384 dimensiones) con
``onnxruntime``: el archivo del modelo pesa ~120 MB.

El modelo se entrenó con secuencias de 128 tokens y la mayoría de los chunks son
más largos. Para no truncarlos, cada chunk se parte en ventanas solapadas, a
cada ventana se le antepone el título de la directriz y el vector del chunk es
el promedio normalizado de los vectores de sus ventanas.

No se exporta desde ``rag_dned.models`` para no exigir ``onnxruntime`` a quien
no usa MiniLM.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

from .embeddings import preparar_chunks

REPOSITORIO = "Xenova/paraphrase-multilingual-MiniLM-L12-v2"
REVISION = "2c4055b12046f11709e9df2c122e59ffbdc2f900"
ARCHIVO_ONNX = "onnx/model_quantized.onnx"
MAX_TOKENS = 128
TOKENS_VENTANA = 120  # deja margen para los tokens especiales
SOLAPE_PALABRAS = 20


def ventanas(
    titulo: str,
    texto: str,
    contar: Callable[[str], int],
    max_tokens: int = TOKENS_VENTANA,
    solape: int = SOLAPE_PALABRAS,
) -> list[str]:
    """``"<título>. <palabras>"`` de a lo sumo ``max_tokens`` según ``contar``."""
    prefijo = f"{titulo}. "
    palabras = texto.split()
    largos = [contar(p) for p in palabras]
    base = contar(prefijo)
    salida, inicio = [], 0
    while inicio < len(palabras):
        fin, total = inicio, base
        while fin < len(palabras) and total + largos[fin] <= max_tokens:
            total += largos[fin]
            fin += 1
        fin = max(fin, inicio + 1)  # siempre avanza al menos una palabra
        salida.append(prefijo + " ".join(palabras[inicio:fin]))
        if fin >= len(palabras):
            break
        inicio = max(inicio + 1, fin - solape)
    return salida


def _normalizar(vector: np.ndarray) -> np.ndarray:
    vector = np.asarray(vector, dtype=np.float32)
    return vector / max(float(np.linalg.norm(vector)), 1e-12)


class MiniLM:
    """Codificador: descarga el modelo de Hugging Face la primera vez."""

    repositorio = REPOSITORIO
    revision = REVISION
    max_tokens = MAX_TOKENS

    def __init__(self):
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        def descargar(archivo: str) -> str:
            return hf_hub_download(self.repositorio, archivo, revision=self.revision)

        opciones = ort.SessionOptions()
        opciones.enable_cpu_mem_arena = False  # evita que la memoria crezca entre consultas
        self.sesion = ort.InferenceSession(
            descargar(ARCHIVO_ONNX), opciones, providers=["CPUExecutionProvider"]
        )
        # Una sola copia del tokenizador: su vocabulario ocupa ~250 MB en memoria.
        self.tokenizador = Tokenizer.from_file(descargar("tokenizer.json"))
        self.tokenizador.no_padding()
        self.tokenizador.no_truncation()

    def contar(self, texto: str) -> int:
        return len(self.tokenizador.encode(texto, add_special_tokens=False).ids)

    def codificar(self, texto: str) -> np.ndarray:
        """Vector normalizado (promedio de los tokens) de un texto."""
        ids = self.tokenizador.encode(texto).ids
        if len(ids) > self.max_tokens:
            ids = ids[: self.max_tokens - 1] + ids[-1:]  # conserva el token de cierre
        ids = np.array([ids], dtype=np.int64)
        entradas = {
            "input_ids": ids,
            "attention_mask": np.ones_like(ids),
            "token_type_ids": np.zeros_like(ids),
        }
        nombres = [e.name for e in self.sesion.get_inputs()]
        salida = self.sesion.run(None, {n: entradas[n] for n in nombres})[0]
        return _normalizar(salida[0].mean(axis=0))

    def codificar_consulta(self, texto: str) -> np.ndarray:
        return self.codificar(texto)

    def codificar_chunk(self, titulo: str, texto: str) -> np.ndarray:
        partes = ventanas(titulo, texto, self.contar)
        return _normalizar(np.mean([self.codificar(p) for p in partes], axis=0))


def vectorizar_chunks(modelo: MiniLM, chunks: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    """Chunks filtrados (como en los demás modelos) y un vector por cada uno."""
    chunks = preparar_chunks(chunks)
    vectores = [modelo.codificar_chunk(t, x) for t, x in zip(chunks["titulo"], chunks["texto"])]
    return chunks, np.vstack(vectores)
