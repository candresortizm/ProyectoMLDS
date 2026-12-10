import pytest

from rag_dned.rag.almacen import indexar
from rag_dned.rag.pipeline import RAG, SIN_RESULTADOS, Respuesta


def test_responde_con_fuentes(tmp_path, embedder_falso, cliente_falso):
    indexar(embedder_falso, tmp_path)
    r = RAG(embedder_falso, tmp_path, cliente_falso).responder("x", k=2)
    assert r.texto == "respuesta"
    assert len(r.fuentes) == 2
    assert r.fuentes[0].texto in cliente_falso.argumentos["messages"][1]["content"]


def test_buscar_no_necesita_clave(tmp_path, embedder_falso, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    indexar(embedder_falso, tmp_path)
    assert len(RAG(embedder_falso, tmp_path).buscar("x", k=3)) == 3


@pytest.mark.parametrize("consulta", ["", "   "])
def test_consulta_vacia(tmp_path, embedder_falso, consulta):
    with pytest.raises(ValueError):
        RAG(embedder_falso, tmp_path).buscar(consulta)


def test_sin_vector_no_llama_al_llm(tmp_path, embedder_falso, cliente_falso):
    indexar(embedder_falso, tmp_path)
    r = RAG(embedder_falso, tmp_path, cliente_falso).responder("desconocido")
    assert r == Respuesta(SIN_RESULTADOS, [])
    assert cliente_falso.llamadas == 0
