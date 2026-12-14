"""Genera los datos que usa la app en la nube (``app/datos/``), que sí se suben al repositorio.

``data/`` no se versiona, así que el servidor no tiene el corpus. Este script
guarda los fragmentos (con el enlace al PDF oficial) y sus vectores e5 ya
calculados. Vuelva a correrlo si cambian el corpus o el modelo.

    uv run python scripts/deployment/preparar_datos.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from rag_dned.rag.embedders import RAIZ, crear_embedder

MODELO = "e5"
SALIDA = RAIZ / "app" / "datos"
COLUMNAS = ["chunk_id", "num_directriz", "titulo", "titulo_seccion", "texto", "url_fuente"]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    chunks, vectores = crear_embedder(MODELO).corpus()
    documentos = pd.read_csv(RAIZ / "data" / "processed" / "documentos.csv")
    chunks = chunks.merge(documentos[["num_directriz", "url_fuente"]], on="num_directriz", how="left")
    if chunks["url_fuente"].isna().any():
        raise ValueError("Hay fragmentos sin enlace a su PDF")

    SALIDA.mkdir(parents=True, exist_ok=True)
    chunks[COLUMNAS].to_csv(SALIDA / "chunks.csv", index=False, encoding="utf-8")
    np.save(SALIDA / "vectores.npy", vectores.astype(np.float32))
    manifiesto = {
        "modelo": MODELO,
        "num_vectores": len(vectores),
        "dimension": int(vectores.shape[1]),
        "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (SALIDA / "manifest.json").write_text(json.dumps(manifiesto, indent=2), encoding="utf-8")
    print(f"✅ {len(vectores)} fragmentos guardados en {SALIDA}")


if __name__ == "__main__":
    main()
