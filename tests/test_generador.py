import groq
import httpx
import pytest

from rag_dned.rag.generador import (
    MODELO_DEFECTO,
    ErrorGroq,
    FaltaClaveGroq,
    construir_mensajes,
    generar,
    reformular,
)

MENSAJES = [{"role": "user", "content": "hola"}]


def test_mensajes_incluyen_fuentes(fragmento):
    sistema, usuario = construir_mensajes("¿Puedo usar Linux?", [fragmento])
    assert sistema["role"] == "system"
    assert "español" in sistema["content"]
    assert f"Directriz No. {fragmento.num_directriz}" in usuario["content"]
    assert fragmento.texto in usuario["content"]
    assert "¿Puedo usar Linux?" in usuario["content"]


def test_sin_clave(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(FaltaClaveGroq, match="GROQ_API_KEY"):
        generar(MENSAJES)


def test_usa_modelo_de_entorno(monkeypatch, cliente_falso):
    monkeypatch.setenv("GROQ_MODEL", "m")
    assert generar(MENSAJES, cliente=cliente_falso) == "respuesta"
    assert cliente_falso.argumentos["model"] == "m"
    assert cliente_falso.argumentos["messages"] == MENSAJES


def test_modelo_por_defecto(monkeypatch, cliente_falso):
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    generar(MENSAJES, cliente=cliente_falso)
    assert cliente_falso.argumentos["model"] == MODELO_DEFECTO == "openai/gpt-oss-20b"


def _error_groq(clase, codigo=None):
    peticion = httpx.Request("POST", "https://api.groq.com")
    if codigo is None:
        return clase(request=peticion)
    return clase("fallo", response=httpx.Response(codigo, request=peticion), body=None)


@pytest.mark.parametrize(
    "error, mensaje",
    [
        (_error_groq(groq.AuthenticationError, 401), "GROQ_API_KEY"),
        (_error_groq(groq.RateLimitError, 429), "límite de uso"),
        (_error_groq(groq.NotFoundError, 404), "GROQ_MODEL"),
        (_error_groq(groq.APIConnectionError), "conexión"),
        (_error_groq(groq.InternalServerError, 500), "--solo-buscar"),
    ],
)
def test_errores_de_groq_se_explican(cliente_falso, error, mensaje):
    def fallar(**_):
        raise error

    cliente_falso.chat.completions.create = fallar
    with pytest.raises(ErrorGroq, match=mensaje):
        generar(MENSAJES, cliente=cliente_falso)


def test_sin_historial_no_reformula(cliente_falso):
    assert reformular("¿Y en las sedes?", [], cliente=cliente_falso) == "¿Y en las sedes?"
    assert cliente_falso.llamadas == 0


def test_con_historial_reformula_la_pregunta(cliente_falso):
    cliente_falso.respuesta = "¿Se puede instalar Linux en las sedes?"
    historial = [{"role": "user", "content": "¿Se puede instalar Linux?"}]

    assert reformular("¿Y en las sedes?", historial, cliente=cliente_falso) == cliente_falso.respuesta
    assert "¿Se puede instalar Linux?" in cliente_falso.argumentos["messages"][1]["content"]
