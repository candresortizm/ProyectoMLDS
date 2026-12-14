"""Carga los vectores de cada modelo en ChromaDB (``data/chroma/``).

Antes hay que haber generado los vectores del modelo:

    uv run python scripts/training/train_doc2vec.py   # Doc2Vec
    uv run python scripts/training/main.py            # Jina

MiniLM y e5 no necesitan paso previo: calculan sus vectores al indexar.

Uso (desde la raíz del repositorio):

    uv run python scripts/rag/indexar.py                   # todos
    uv run python scripts/rag/indexar.py --modelo doc2vec  # solo uno
"""

from __future__ import annotations

import argparse
import sys

from rag_dned.rag.almacen import INDICE_DIR, indexar
from rag_dned.rag.embedders import EMBEDDERS, crear_embedder


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--modelo", choices=[*EMBEDDERS, "todos"], default="todos")
    args = parser.parse_args()

    nombres = list(EMBEDDERS) if args.modelo == "todos" else [args.modelo]
    for nombre in nombres:
        total = indexar(crear_embedder(nombre))
        print(f"✅ {nombre}: {total} fragmentos indexados en {INDICE_DIR}")


if __name__ == "__main__":
    main()
