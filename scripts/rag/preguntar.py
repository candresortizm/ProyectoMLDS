"""Hace una pregunta al RAG desde la terminal.

Requiere el índice (``scripts/rag/indexar.py``) y, para redactar la respuesta,
la variable de entorno ``GROQ_API_KEY``.

Uso (desde la raíz del repositorio):

    uv run python scripts/rag/preguntar.py "¿Puedo instalar Linux?"
    uv run python scripts/rag/preguntar.py "¿Puedo instalar Linux?" --modelo doc2vec --solo-buscar
    uv run python scripts/rag/preguntar.py "¿Puedo instalar Linux?" --hibrido
"""

from __future__ import annotations

import argparse
import sys

from rag_dned.rag.embedders import EMBEDDERS, crear_embedder
from rag_dned.rag.generador import FaltaClaveGroq
from rag_dned.rag.pipeline import RAG, SIN_RESULTADOS


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pregunta")
    parser.add_argument("--modelo", choices=list(EMBEDDERS), default="e5")
    parser.add_argument("--hibrido", action="store_true", help="fusionar el embedding con BM25")
    parser.add_argument("--k", type=int, default=5, help="número de fragmentos a recuperar")
    parser.add_argument("--solo-buscar", action="store_true", help="no usar Groq; solo mostrar fragmentos")
    args = parser.parse_args()

    rag = RAG(crear_embedder(args.modelo), hibrido=args.hibrido)
    try:
        if args.solo_buscar:
            fuentes = rag.buscar(args.pregunta, args.k)
            if not fuentes:
                print(SIN_RESULTADOS)
        else:
            respuesta = rag.responder(args.pregunta, args.k)
            print(respuesta.texto)
            fuentes = respuesta.fuentes
    except (FaltaClaveGroq, FileNotFoundError, RuntimeError, ValueError) as error:
        sys.exit(f"Error: {error}")

    if fuentes:
        print("\nFragmentos usados:")
    for f in fuentes:
        print(f"  [{f.similitud:.3f}] Directriz No. {f.num_directriz} - {f.titulo} ({f.chunk_id})")


if __name__ == "__main__":
    main()
