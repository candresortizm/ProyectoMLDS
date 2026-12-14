"""``multilingual-e5-small`` en ONNX cuantizado (384 dimensiones, sin ``torch``).

Comparte el codificador de MiniLM. Cambian dos cosas: admite 512 tokens, así que
los chunks entran completos, y fue entrenado con los prefijos ``query:`` y
``passage:`` (Wang et al., 2024).
"""

from __future__ import annotations

import numpy as np

from .minilm import MiniLM


class E5Small(MiniLM):
    repositorio = "Xenova/multilingual-e5-small"
    revision = "761b726dd34fb83930e26aab4e9ac3899aa1fa78"
    max_tokens = 512

    def codificar_consulta(self, texto: str) -> np.ndarray:
        return self.codificar(f"query: {texto}")

    def codificar_chunk(self, titulo: str, texto: str) -> np.ndarray:
        return self.codificar(f"passage: {titulo}. {texto}")
