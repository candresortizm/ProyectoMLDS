"""Evalúa la recuperación con Recall@k, MRR@k, nDCG@k y HR@k sobre todo el corpus.

Requiere los datos procesados y, según el modelo, sus vectores (ver README):

    uv run python scripts/training/train_doc2vec.py   # doc2vec
    uv run python scripts/training/main.py            # jina

Uso (desde la raíz del repositorio):

    uv run python scripts/evaluation/main.py                    # todos
    uv run python scripts/evaluation/main.py --modelos minilm   # solo algunos

Las consultas etiquetadas están en ``scripts/evaluation/consultas.csv``. Las
métricas y el detalle por consulta quedan en ``scripts/evaluation/resultados/``.

También evalúa un modelo cualquiera de ``sentence-transformers`` con un CSV
propio (columnas ``query``, ``document``, ``relevance``). Cada consulta se
compara contra todos los documentos del CSV:

    uv run python scripts/evaluation/main.py --model ID_o_ruta --data pares.csv
"""

from __future__ import annotations

import argparse
import json
import sys
from math import comb
from pathlib import Path

import numpy as np
import pandas as pd

from rag_dned.evaluation import evaluar, evaluar_embedder, metricas_ranking, puntuador_bm25
from rag_dned.evaluation.metricas import KS

AQUI = Path(__file__).resolve().parent
CONSULTAS_CSV = AQUI / "consultas.csv"
RESULTADOS_DIR = AQUI / "resultados"
MODELOS = ["bm25", "doc2vec", "minilm", "minilm+bm25", "e5", "e5+bm25", "jina"]


def evaluar_modelo(nombre: str, consultas: pd.DataFrame, ks):
    if nombre == "bm25":
        from rag_dned.preprocessing import tokens_lexicos
        from rag_dned.rag.embedders import CHUNKS_CSV
        from rag_dned.models.doc2vec import preparar_tokens

        chunks = preparar_tokens(pd.read_csv(CHUNKS_CSV))
        documentos = [tokens.split() for tokens in chunks["tokens_modelo"]]
        return evaluar(chunks, puntuador_bm25(documentos, tokens_lexicos), consultas, ks)

    from rag_dned.rag.embedders import crear_embedder

    base, _, lexico = nombre.partition("+")
    return evaluar_embedder(crear_embedder(base), consultas, ks, hibrido=bool(lexico))


def mcnemar_exacto(aciertos_a: np.ndarray, aciertos_b: np.ndarray) -> tuple[int, int, float]:
    """Consultas que acierta solo A, solo B, y valor p bilateral."""
    solo_a = int((aciertos_a & ~aciertos_b).sum())
    solo_b = int((aciertos_b & ~aciertos_a).sum())
    n = solo_a + solo_b
    p = min(1.0, 2 * sum(comb(n, i) for i in range(min(solo_a, solo_b) + 1)) / 2**n) if n else 1.0
    return solo_a, solo_b, p


def evaluar_proyecto(modelos: list[str], ruta_consultas: Path, salida: Path, ks) -> None:
    consultas = pd.read_csv(ruta_consultas)
    resumenes, detalles = {}, {}
    for nombre in modelos:
        detalles[nombre], resumenes[nombre] = evaluar_modelo(nombre, consultas, ks)

    for nivel in ("directriz", "chunk"):
        tabla = pd.DataFrame({m: r[nivel] for m, r in resumenes.items()}).T
        print(f"\nNivel {nivel} ({len(consultas)} consultas)\n{tabla.round(3).T.to_string()}")

    print("\nNivel directriz por tipo de consulta")
    por_tipo = {}
    for nombre, detalle in detalles.items():
        for tipo, grupo in detalle.groupby("tipo", sort=False):
            rangos = grupo["rank"].astype(float).to_numpy()
            rankings = [
                ([] if np.isnan(r) else [0] * (int(r) - 1) + [1], [1]) for r in rangos
            ]
            por_tipo[f"{nombre} | {tipo}"] = metricas_ranking(rankings, ks)
    print(pd.DataFrame(por_tipo).T[["hr@1", "hr@3", "hr@5", "mrr", "ndcg@5"]].round(3).to_string())

    if len(modelos) > 1:
        print("\nMcNemar exacto sobre HR@1 (solo A / solo B / p)")
        for i, a in enumerate(modelos):
            for b in modelos[i + 1:]:
                solo_a, solo_b, p = mcnemar_exacto(
                    (detalles[a]["rank"] == 1).to_numpy(), (detalles[b]["rank"] == 1).to_numpy()
                )
                print(f"  {a} vs {b}: {solo_a} / {solo_b} / {p:.4f}")

    salida.mkdir(parents=True, exist_ok=True)
    (salida / "metricas.json").write_text(
        json.dumps(resumenes, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    pd.concat(detalles, names=["modelo", None]).reset_index(level=0).astype(
        {"rank": "Int64", "predicha": "Int64"}
    ).to_csv(salida / "detalle.csv", index=False, encoding="utf-8")
    print(f"\nResultados guardados en {salida}")


def evaluar_csv(ruta_modelo: str, ruta_csv: Path, ks, dispositivo: str | None) -> None:
    from sentence_transformers import SentenceTransformer

    pares = pd.read_csv(ruta_csv, encoding="utf-8-sig").dropna(subset=["query", "document"])
    faltan = {"query", "document", "relevance"} - set(pares.columns)
    if faltan:
        raise ValueError(f"Faltan columnas en el CSV: {', '.join(sorted(faltan))}")

    documentos = pares["document"].unique().tolist()
    consultas = pares["query"].unique().tolist()
    modelo = SentenceTransformer(ruta_modelo, device=dispositivo, trust_remote_code=True)
    matriz = modelo.encode(documentos, normalize_embeddings=True)
    vectores = modelo.encode(consultas, normalize_embeddings=True)

    rankings = []
    for consulta, vector in zip(consultas, vectores):
        anotados = pares[pares["query"] == consulta]
        relevancia = dict(zip(anotados["document"], anotados["relevance"].astype(float)))
        orden = np.argsort(-(matriz @ vector), kind="stable")
        rankings.append(([relevancia.get(documentos[i], 0) for i in orden], list(relevancia.values())))
    print(json.dumps(metricas_ranking(rankings, ks), indent=2))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--modelos", nargs="+", choices=MODELOS, default=MODELOS)
    parser.add_argument("--consultas", type=Path, default=CONSULTAS_CSV)
    parser.add_argument("--salida", type=Path, default=RESULTADOS_DIR)
    parser.add_argument("--ks", nargs="+", type=int, default=list(KS))
    parser.add_argument("--model", help="modelo para evaluar con --data")
    parser.add_argument("--data", type=Path, help="CSV con query, document y relevance")
    parser.add_argument("--device", default=None, help="cpu, cuda o mps (modo --data)")
    args = parser.parse_args()

    if any(k <= 0 for k in args.ks):
        parser.error("--ks deben ser positivos")
    ks = sorted(set(args.ks))
    if args.data or args.model:
        if not (args.data and args.model):
            parser.error("--model y --data van juntos")
        evaluar_csv(args.model, args.data, ks, args.device)
    else:
        ks = sorted({*ks, 1, 3, 5})  # los usa la tabla por tipo de consulta
        evaluar_proyecto(args.modelos, args.consultas, args.salida, ks)


if __name__ == "__main__":
    main()
