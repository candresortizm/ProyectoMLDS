import numpy as np

from rag_dned.models.doc2vec import (
    entrenar_doc2vec,
    matriz_chunks,
    preparar_tokens,
    vectorizar_consulta,
)


def _entrenar(chunks):
    return entrenar_doc2vec(preparar_tokens(chunks, tokenizar=str.split), epochs=20, min_count=1)


def test_antepone_los_tokens_del_titulo(chunks_prueba):
    chunks = preparar_tokens(chunks_prueba, tokenizar=str.split)
    assert chunks.loc[0, "tokens_modelo"].startswith("Servicio de telefonía servicio telefonía")


def test_entrena_un_vector_por_chunk(chunks_prueba):
    chunks = preparar_tokens(chunks_prueba, tokenizar=str.split)
    modelo = entrenar_doc2vec(chunks, epochs=20, min_count=1)
    matriz = matriz_chunks(modelo, chunks["chunk_id"].tolist())
    assert matriz.shape == (4, 100)
    assert np.allclose(np.linalg.norm(matriz, axis=1), 1, atol=1e-5)


def test_consulta_es_determinista(chunks_prueba):
    modelo = _entrenar(chunks_prueba)
    a = vectorizar_consulta(modelo, "telefonía", str.split)
    b = vectorizar_consulta(modelo, "telefonía", str.split)
    assert np.array_equal(a, b)


def test_consulta_sin_palabras_conocidas(chunks_prueba):
    modelo = _entrenar(chunks_prueba)
    assert vectorizar_consulta(modelo, "xyzzy qwerty", str.split) is None
