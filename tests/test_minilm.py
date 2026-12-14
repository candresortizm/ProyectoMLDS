"""Ventanas de tokens de MiniLM (sin descargar el modelo: cada palabra es un token)."""

from __future__ import annotations

from rag_dned.models.minilm import ventanas


def contar(texto: str) -> int:
    return len(texto.split())


def test_texto_corto_queda_en_una_ventana():
    assert ventanas("T", "a b c", contar, max_tokens=10, solape=2) == ["T. a b c"]


def test_texto_largo_se_parte_sin_perder_palabras_y_con_titulo():
    palabras = [f"p{i}" for i in range(20)]
    salida = ventanas("Título", " ".join(palabras), contar, max_tokens=8, solape=2)

    assert len(salida) > 1
    assert all(v.startswith("Título. ") and contar(v) <= 8 for v in salida)
    assert {p for v in salida for p in v.split()[1:]} == set(palabras)
    assert salida[0].split()[-2:] == salida[1].split()[1:3]


def test_una_palabra_mas_larga_que_la_ventana_no_bloquea():
    assert len(ventanas("T", "a b c", contar, max_tokens=1, solape=5)) == 3
