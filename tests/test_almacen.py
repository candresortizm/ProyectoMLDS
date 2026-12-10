import pytest

from rag_dned.rag.almacen import consultar, indexar
from rag_dned.rag.embedders import crear_embedder


def test_devuelve_el_mas_parecido(tmp_path, embedder_falso):
    indexar(embedder_falso, tmp_path)
    r = consultar("falso", embedder_falso.consulta("x"), k=2, directorio=tmp_path)
    assert len(r) == 2
    assert r[0].chunk_id == "Directriz_1#0"
    assert r[0].num_directriz == 1
    assert r[0].titulo == "Servicio de telefonía"
    assert r[0].similitud == pytest.approx(1.0, abs=1e-5)


def test_indexar_dos_veces_no_duplica(tmp_path, embedder_falso):
    indexar(embedder_falso, tmp_path)
    assert indexar(embedder_falso, tmp_path) == 4
    assert len(consultar("falso", embedder_falso.consulta("x"), 10, tmp_path)) == 4


def test_sin_indice(tmp_path, embedder_falso):
    with pytest.raises(RuntimeError, match="indexar.py"):
        consultar("falso", embedder_falso.consulta("x"), 3, tmp_path)


def test_modelo_desconocido():
    with pytest.raises(ValueError, match="doc2vec"):
        crear_embedder("otro")
