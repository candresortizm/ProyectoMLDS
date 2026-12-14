"""Métricas de recuperación sobre el corpus completo.

Cada consulta se compara contra **todos** los candidatos, no solo contra los que
tienen anotados. Se mide en dos niveles:

* ``directriz``: cada directriz se califica con su mejor chunk y hay una sola
  correcta por consulta, así que Recall@k coincide con HR@k.
* ``chunk``: son relevantes todos los chunks de la directriz correcta (la
  anotación disponible no distingue cuál de ellos responde).
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

from rag_dned.rag.hibrido import fusionar_rrf, puntuador_bm25, tokens_simples

KS = (1, 3, 5, 10)
Puntuador = Callable[[str], "np.ndarray | None"]


def _dcg(ganancias) -> float:
    ganancias = np.asarray(ganancias, dtype=float)
    return float(np.sum((2**ganancias - 1) / np.log2(np.arange(2, len(ganancias) + 2))))


def metricas_ranking(rankings: list[tuple[list, list]], ks=KS) -> dict[str, float]:
    """Promedios por consulta.

    Cada elemento de ``rankings`` es ``(ganancias, relevantes)``: la relevancia de
    cada candidato en el orden recuperado (lista vacía si no se pudo buscar) y la
    de todos los relevantes del corpus.
    """
    rankings = [(g, [r for r in rel if r > 0]) for g, rel in rankings]
    rankings = [(g, rel) for g, rel in rankings if rel]
    if not rankings:
        raise ValueError("Ninguna consulta tiene documentos relevantes")

    def reciproco(ganancias) -> float:
        return next((1 / i for i, g in enumerate(ganancias, 1) if g > 0), 0.0)

    metricas = {}
    for k in ks:
        metricas[f"hr@{k}"] = np.mean([any(g > 0 for g in gan[:k]) for gan, _ in rankings])
        metricas[f"recall@{k}"] = np.mean(
            [sum(g > 0 for g in gan[:k]) / len(rel) for gan, rel in rankings]
        )
        metricas[f"mrr@{k}"] = np.mean([reciproco(gan[:k]) for gan, _ in rankings])
        metricas[f"ndcg@{k}"] = np.mean(
            [_dcg(gan[:k]) / _dcg(sorted(rel, reverse=True)[:k]) for gan, rel in rankings]
        )
    metricas["mrr"] = np.mean([reciproco(gan) for gan, _ in rankings])
    return {nombre: float(valor) for nombre, valor in metricas.items()}


def evaluar(
    chunks: pd.DataFrame, puntuar: Puntuador, consultas: pd.DataFrame, ks=KS
) -> tuple[pd.DataFrame, dict[str, dict[str, float]]]:
    """Evalúa ``puntuar`` (consulta -> un puntaje por chunk, o ``None``).

    ``consultas`` necesita las columnas ``num_directriz``, ``tipo`` y ``consulta``.
    Devuelve el detalle por consulta (``rank`` de la directriz correcta; vacío si
    no hubo resultados) y las métricas por nivel.
    """
    directrices = chunks["num_directriz"].to_numpy()
    por_directriz, por_chunk, filas = [], [], []
    for consulta in consultas.itertuples():
        correcta = consulta.num_directriz
        relevantes = [1] * int((directrices == correcta).sum())
        puntajes = puntuar(consulta.consulta)
        orden, ranking = [], []
        if puntajes is not None:
            orden = np.argsort(-puntajes, kind="stable")
            ranking = list(dict.fromkeys(directrices[orden]))  # orden del mejor chunk
        por_chunk.append(([int(directrices[i] == correcta) for i in orden], relevantes))
        por_directriz.append(([int(d == correcta) for d in ranking], [1]))
        filas.append({
            "num_directriz": correcta,
            "tipo": consulta.tipo,
            "consulta": consulta.consulta,
            "predicha": int(ranking[0]) if ranking else None,
            "rank": ranking.index(correcta) + 1 if correcta in ranking else None,
        })
    resumen = {
        "directriz": metricas_ranking(por_directriz, ks),
        "chunk": metricas_ranking(por_chunk, ks),
    }
    return pd.DataFrame(filas), resumen


def evaluar_embedder(embedder, consultas: pd.DataFrame, ks=KS, hibrido: bool = False):
    """``evaluar`` con la similitud coseno de un ``Embedder``, sola o fusionada con BM25."""
    chunks, vectores = embedder.corpus()

    if hibrido:
        bm25 = puntuador_bm25([tokens_simples(f"{t}. {x}") for t, x in zip(chunks["titulo"], chunks["texto"])])

    def puntuar(texto: str):
        vector = embedder.consulta(texto)
        if vector is None:
            return None
        puntajes = vectores @ vector
        return fusionar_rrf(puntajes, bm25(texto)) if hibrido else puntajes

    return evaluar(chunks, puntuar, consultas, ks)
