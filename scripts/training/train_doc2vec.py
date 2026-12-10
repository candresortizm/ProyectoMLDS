"""Entrena el modelo Doc2Vec sobre los chunks y lo guarda en ``models/``.

Requiere haber corrido antes ``scripts/preprocessing/main.py`` e instalar los
extras ``nlp`` y ``modelos``.

Uso (desde la raíz del repositorio):

    uv run python scripts/training/train_doc2vec.py
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pandas as pd

from rag_dned.models.doc2vec import RUTA_MODELO, entrenar_doc2vec, preparar_tokens

RAIZ = Path(__file__).resolve().parents[2]
PROCESSED_DIR = RAIZ / "data" / "processed"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--processed-dir", type=Path, default=PROCESSED_DIR)
    parser.add_argument("--salida", type=Path, default=RUTA_MODELO)
    args = parser.parse_args()

    print("1. Preparando chunks...")
    chunks = preparar_tokens(pd.read_csv(args.processed_dir / "chunks.csv"))
    print(f"   {len(chunks)} chunks de {chunks['num_directriz'].nunique()} directrices")

    print("2. Entrenando Doc2Vec...")
    inicio = time.time()
    modelo = entrenar_doc2vec(chunks)
    print(f"   {time.time() - inicio:.1f} s | vocabulario: {len(modelo.wv)} palabras")

    args.salida.parent.mkdir(parents=True, exist_ok=True)
    modelo.save(str(args.salida))
    print(f"\n✅ Modelo guardado en {args.salida}")


if __name__ == "__main__":
    main()
