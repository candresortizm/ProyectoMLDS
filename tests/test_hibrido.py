"""BM25 con tokenizador simple y fusión de rankings."""

from __future__ import annotations

import numpy as np

from rag_dned.rag.hibrido import fusionar_rrf, puntuador_bm25, tokens_simples


def test_tokens_sin_tildes_stopwords_ni_plurales():
    assert tokens_simples("¿Cómo compro los Teléfonos de la sede?") == ["compro", "telefo", "sede"]


def test_bm25_puntua_mas_al_documento_con_la_palabra():
    puntuar = puntuador_bm25([["firewall", "red"], ["carne", "foto"]], str.split)

    assert np.argmax(puntuar("firewall")) == 0
    assert puntuar("nada") is None


def test_rrf_premia_estar_arriba_en_ambos_rankings():
    fusion = fusionar_rrf(np.array([0.9, 0.8, 0.1]), np.array([0.0, 5.0, 1.0]))

    # el primero no tiene ninguna palabra: solo suma por el ranking semántico
    assert np.argsort(-fusion).tolist() == [1, 2, 0]


def test_rrf_ignora_un_buscador_sin_resultados():
    fusion = fusionar_rrf(np.array([0.1, 0.9]), None)

    assert np.argmax(fusion) == 1
