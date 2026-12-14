"""Chat sobre las Directrices Técnicas de la DNED.

Uso local (desde la raíz del repositorio):

    uv run --extra app streamlit run app/streamlit_app.py

Tiene dos modos: solo búsqueda (sin clave) y respuesta redactada con Groq. La clave
la escribe cada usuario en la barra lateral, o la configura quien publica la app en
``GROQ_API_KEY`` (entorno o *secrets*).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from groq import Groq

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "src"))  # el paquete no se instala en la nube

from rag_dned.rag.embedders import crear_embedder  # noqa: E402
from rag_dned.rag.generador import generar, construir_mensajes, reformular  # noqa: E402
from rag_dned.rag.memoria import IndiceMemoria  # noqa: E402
from rag_dned.rag.pipeline import RAG, SIN_RESULTADOS  # noqa: E402

DATOS = AQUI / "datos"
MAX_CARACTERES = 500
EJEMPLOS = [
    "¿Puedo instalar Linux en los equipos de la universidad?",
    "¿Cuánto tiempo tiene el proveedor para resolver una falla urgente?",
    "¿Qué requisitos tiene comprar un firewall?",
]

st.set_page_config(page_title="Directrices DNED", page_icon="📘")


@st.cache_resource(show_spinner="Cargando el modelo (la primera vez tarda un poco)...")
def cargar():
    """Embedder, índice y enlaces a los PDF; se comparten entre todas las sesiones."""
    chunks = pd.read_csv(DATOS / "chunks.csv")
    embedder = crear_embedder("e5")
    embedder.consulta("inicio")  # descarga y carga el modelo ahora
    enlaces = dict(zip(chunks["num_directriz"], chunks["url_fuente"]))
    return embedder, IndiceMemoria(chunks, np.load(DATOS / "vectores.npy")), enlaces


def clave_del_servidor() -> str | None:
    """Clave de quien publica la app (entorno o *secrets*), si la configuró."""
    if os.environ.get("GROQ_API_KEY"):
        return os.environ["GROQ_API_KEY"]
    try:
        return st.secrets["GROQ_API_KEY"]
    except (KeyError, FileNotFoundError):
        return None


def mostrar_fuentes(fuentes, enlaces) -> None:
    if not fuentes:
        return
    with st.expander(f"Fuentes ({len(fuentes)} fragmentos)"):
        for f in fuentes:
            st.markdown(
                f"**[Directriz No. {f.num_directriz}]({enlaces[f.num_directriz]})** · {f.titulo}"
            )
            st.text(f.texto if len(f.texto) <= 400 else f.texto[:400].rsplit(" ", 1)[0] + " …")


def responder(rag: RAG, pregunta: str, historial: list[dict], k: int, cliente=None):
    """Devuelve ``(texto, fuentes)``. Sin ``cliente`` de Groq solo busca; si Groq falla, igual
    entrega los fragmentos."""
    busqueda = reformular(pregunta, historial, cliente=cliente) if cliente else pregunta
    fuentes = rag.buscar(busqueda, k)
    if not fuentes:
        return SIN_RESULTADOS, []
    if not cliente:
        return "Estos son los fragmentos más relacionados con su pregunta.", fuentes
    try:
        return generar(construir_mensajes(busqueda, fuentes), cliente=cliente), fuentes
    except RuntimeError as error:
        motivo = str(error).split(" Para ver solo")[0]  # el consejo es de la terminal
        motivo = motivo.replace("la variable GROQ_API_KEY", "que esté bien escrita")
        return f"No pude redactar la respuesta: {motivo} Puede revisar las fuentes.", fuentes


st.title("📘 Directrices Técnicas DNED")
st.caption("Pregunte sobre las directrices de la Universidad Nacional de Colombia.")

SOLO_BUSQUEDA, CON_IA = "Solo búsqueda", "Búsqueda + respuesta con IA"
del_servidor = clave_del_servidor()

with st.sidebar:
    modo = st.radio(
        "Modo",
        [SOLO_BUSQUEDA, CON_IA],
        index=1 if del_servidor else 0,
        help="Solo búsqueda muestra los fragmentos. Con IA, un modelo de Groq redacta la respuesta.",
    )
    clave = None
    if modo == CON_IA:
        escrita_por_usuario = st.text_input(
            "API key de Groq",
            type="password",
            placeholder="gsk_...",
            help="Se usa solo en esta sesión y no se guarda. Se crea gratis en console.groq.com/keys",
        ).strip()
        clave = escrita_por_usuario or del_servidor
        if not clave:
            st.warning("Escriba su API key para que la IA responda. Mientras tanto, solo se busca.")
        elif not escrita_por_usuario:
            st.caption("Usando la clave configurada en el servidor.")
    st.divider()
    k = st.slider("Fragmentos a consultar", 3, 8, 5)
    hibrido = st.toggle(
        "Búsqueda híbrida (BM25)", help="Combina el significado con las palabras exactas."
    )
    if st.button("Nueva conversación", use_container_width=True):
        st.session_state.mensajes = []
    st.divider()
    st.caption(
        "Las respuestas las redacta un modelo de lenguaje y pueden tener errores: "
        "verifique en el PDF oficial enlazado en las fuentes."
    )

embedder, indice, enlaces = cargar()
rag = RAG(embedder, hibrido=hibrido, indice=indice)
mensajes = st.session_state.setdefault("mensajes", [])

for mensaje in mensajes:
    with st.chat_message(mensaje["role"]):
        st.markdown(mensaje["content"])
        mostrar_fuentes(mensaje.get("fuentes"), enlaces)

escrita = st.chat_input("Escriba su pregunta", max_chars=MAX_CARACTERES)
ejemplo = None
if not mensajes:
    hueco = st.empty()
    with hueco.container():
        for texto in EJEMPLOS:
            if st.button(texto, use_container_width=True):
                ejemplo = texto
    if ejemplo or escrita:
        hueco.empty()

pregunta = (escrita or ejemplo or "").strip()
if pregunta:
    historial = [{"role": m["role"], "content": m["content"]} for m in mensajes]
    with st.chat_message("user"):
        st.markdown(pregunta)
    with st.chat_message("assistant"):
        with st.spinner("Buscando en las directrices..."):
            cliente = Groq(api_key=clave) if clave else None
            texto, fuentes = responder(rag, pregunta, historial, k, cliente)
        st.markdown(texto)
        mostrar_fuentes(fuentes, enlaces)
    mensajes.append({"role": "user", "content": pregunta})
    mensajes.append({"role": "assistant", "content": texto, "fuentes": fuentes})
