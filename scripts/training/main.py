"""Embeddings: codifica todos los chunks con el modelo seleccionado (Jina v2 es).

Requiere haber corrido antes ``scripts/preprocessing/main.py`` e instalar el extra
``modelos``. La selección del modelo y del formato (título de la directriz
antepuesto a cada chunk) está justificada en ``scripts/training/modelamiento.ipynb``.

Uso (desde la raíz del repositorio):

    uv run python scripts/training/main.py
    uv run python scripts/training/main.py --dispositivo cpu --batch-size 8

Salidas en ``data/embeddings/`` (listas para cargar en una base de datos vectorial;
la fila ``i`` de ``embeddings.npy`` corresponde a la fila ``i`` de ``chunks.csv``):

    embeddings.npy   matriz (n_chunks, 768) float32, vectores normalizados
    chunks.csv       id, metadatos y textos de cada vector (chunk_id es el id único)
    manifest.json    modelo, dimensión, métrica, fecha y conteos
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from rag_dned.models import (
    MAX_SEQ_LENGTH,
    MIN_TOKENS,
    NOMBRE_MODELO,
    cargar_modelo,
    dispositivo_disponible,
    generar_embeddings,
    preparar_chunks,
)

RAIZ = Path(__file__).resolve().parents[2]
PROCESSED_DIR = RAIZ / "data" / "processed"
EMBEDDINGS_DIR = RAIZ / "data" / "embeddings"

COLUMNAS_METADATOS = [
    "chunk_id", "num_directriz", "documento", "titulo", "titulo_seccion", "texto", "texto_modelo",
]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--processed-dir", type=Path, default=PROCESSED_DIR)
    parser.add_argument("--salida", type=Path, default=EMBEDDINGS_DIR)
    parser.add_argument("--modelo", default=NOMBRE_MODELO)
    parser.add_argument("--dispositivo", default=None, help="cpu, cuda o mps (por defecto, el disponible)")
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--min-tokens", type=int, default=MIN_TOKENS)
    args = parser.parse_args()

    # 1. Chunks con el título de su directriz antepuesto ------------------------
    print("1. Preparando chunks...")
    crudos = pd.read_csv(args.processed_dir / "chunks.csv")
    chunks = preparar_chunks(crudos, min_tokens=args.min_tokens)
    if chunks["chunk_id"].duplicated().any():
        raise ValueError("Hay chunk_id duplicados; la base vectorial necesita ids únicos")
    print(f"   {len(chunks)} chunks de {chunks['num_directriz'].nunique()} directrices "
          f"({len(crudos) - len(chunks)} descartados por tener < {args.min_tokens} tokens)")

    # 2. Embeddings ---------------------------------------------------------------
    dispositivo = args.dispositivo or dispositivo_disponible()
    print(f"2. Generando embeddings con {args.modelo} ({dispositivo})...")
    modelo = cargar_modelo(args.modelo, dispositivo)
    inicio = time.time()
    embeddings = generar_embeddings(modelo, chunks["texto_modelo"].tolist(), args.batch_size)
    print(f"   {embeddings.shape[0]} vectores de {embeddings.shape[1]} dimensiones "
          f"en {time.time() - inicio:.1f} s")

    normas = np.linalg.norm(embeddings, axis=1)
    if not np.allclose(normas, 1, atol=1e-3) or not np.isfinite(embeddings).all():
        raise ValueError("Los embeddings no quedaron normalizados o tienen valores inválidos")

    # Salidas ---------------------------------------------------------------------
    args.salida.mkdir(parents=True, exist_ok=True)
    np.save(args.salida / "embeddings.npy", embeddings)
    chunks[COLUMNAS_METADATOS].to_csv(args.salida / "chunks.csv", index=False, encoding="utf-8")
    manifest = {
        "modelo": args.modelo,
        "dimension": int(embeddings.shape[1]),
        "num_vectores": int(embeddings.shape[0]),
        "num_directrices": int(chunks["num_directriz"].nunique()),
        "normalizados": True,
        "metrica": "coseno (producto punto de vectores normalizados)",
        "texto_codificado": "titulo + '. ' + texto",
        "max_seq_length": MAX_SEQ_LENGTH,
        "min_tokens": args.min_tokens,
        "id": "chunk_id",
        "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (args.salida / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n✅ Embeddings guardados en {args.salida}")
    print("   embeddings.npy, chunks.csv, manifest.json")


if __name__ == "__main__":
    main()
