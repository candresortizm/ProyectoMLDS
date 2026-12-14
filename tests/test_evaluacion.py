"""Métricas de recuperación: cada consulta se compara contra todos los candidatos."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from rag_dned.evaluation import evaluar_embedder, metricas_ranking


def test_un_fallo_en_el_primer_lugar_baja_las_metricas():
    # El relevante queda segundo: el script anterior habría reportado 1.0.
    metricas = metricas_ranking([([0, 1, 0], [1])], ks=(1, 3))

    assert metricas["recall@1"] == 0.0
    assert metricas["mrr@1"] == 0.0
    assert metricas["recall@3"] == 1.0
    assert metricas["mrr@3"] == 0.5
    assert metricas["ndcg@3"] == pytest.approx(1 / np.log2(3))


def test_recall_usa_el_total_de_relevantes():
    metricas = metricas_ranking([([1, 0, 0], [1, 1, 1, 1])], ks=(3,))

    assert metricas["recall@3"] == 0.25
    assert metricas["hr@3"] == 1.0


class EmbedderFalso:
    nombre = "falso"

    def corpus(self):
        chunks = pd.DataFrame({"num_directriz": [1, 1, 2]})
        return chunks, np.array([[1.0, 0.0], [0.6, 0.8], [0.0, 1.0]])

    def consulta(self, texto):
        return {"uno": np.array([1.0, 0.0]), "dos": np.array([0.0, 1.0]), "nada": None}[texto]


def consultas(*filas):
    return pd.DataFrame(filas, columns=["num_directriz", "tipo", "consulta"])


def test_por_directriz_se_califica_con_su_mejor_chunk():
    detalle, resumen = evaluar_embedder(EmbedderFalso(), consultas((2, "literal", "uno")), ks=(1,))

    assert detalle["rank"].tolist() == [2]
    assert resumen["directriz"]["mrr"] == 0.5


def test_por_chunk_todos_los_de_la_directriz_son_relevantes():
    _, resumen = evaluar_embedder(EmbedderFalso(), consultas((1, "literal", "uno")), ks=(1,))

    assert resumen["chunk"]["recall@1"] == 0.5


def test_consulta_sin_vector_cuenta_como_fallo():
    detalle, resumen = evaluar_embedder(EmbedderFalso(), consultas((1, "literal", "nada")), ks=(1, 3))

    assert resumen["directriz"]["recall@3"] == 0.0
    assert resumen["directriz"]["mrr"] == 0.0
