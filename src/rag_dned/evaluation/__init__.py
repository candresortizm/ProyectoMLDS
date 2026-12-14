"""Evaluación de la recuperación: Recall@k, MRR@k, nDCG@k y HR@k."""

from .metricas import evaluar, evaluar_embedder, metricas_ranking, puntuador_bm25

__all__ = ["evaluar", "evaluar_embedder", "metricas_ranking", "puntuador_bm25"]
