"""Procesamiento: limpieza, manejo de valores faltantes y transformación del corpus.

Requiere haber corrido antes ``scripts/data_acquisition/main.py``.

Uso (desde la raíz del repositorio):

    uv run python scripts/preprocessing/main.py
    uv run python scripts/preprocessing/main.py --reextraer-ocr   # OCR a docs sin texto
    uv run python scripts/preprocessing/main.py --sin-lemas       # sin spaCy

Salidas en ``data/processed/``:

    documentos.csv   un registro por directriz: metadatos, texto limpio, conteos
    chunks.csv       fragmentos por sección: texto (semántico) y tokens (léxico)
    faltantes.csv    reporte de valores faltantes antes y después del tratamiento
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from nombre_paquete.database import cargar_corpus
from nombre_paquete.preprocessing import (
    corregir_grafia,
    extraer_metadatos,
    fragmentar_por_secciones,
    imputar_titulos,
    limpiar_texto,
    lineas_repetidas,
    quitar_lineas_repetidas,
    reextraer_con_ocr,
    reporte_faltantes,
    separar_encabezado,
    tiene_texto_suficiente,
    tokens_lexicos,
    unir_lineas,
)

RAIZ = Path(__file__).resolve().parents[2]
RAW_DIR = RAIZ / "data" / "raw"
PROCESSED_DIR = RAIZ / "data" / "processed"

COLUMNAS_FALTANTES = ["texto_limpio", "titulo", "fecha_expedicion"]


def limpiar_documento(texto_crudo: str) -> dict:
    """Limpieza de un documento: grafía, encabezado/cuerpo y artefactos."""
    encabezado, cuerpo = separar_encabezado(corregir_grafia(texto_crudo))
    return {**extraer_metadatos(encabezado), "texto_limpio": limpiar_texto(cuerpo)}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--salida", type=Path, default=PROCESSED_DIR)
    parser.add_argument("--reextraer-ocr", action="store_true",
                        help="aplica OCR a los documentos que quedaron sin texto")
    parser.add_argument("--sin-lemas", action="store_true", help="tokens léxicos sin lematizar")
    args = parser.parse_args()

    text_dir, pdf_dir = args.raw_dir / "text", args.raw_dir / "pdf"
    metadatos = pd.read_csv(args.raw_dir / "documentos.csv")
    corpus = cargar_corpus(text_dir)

    # 1. Limpieza ---------------------------------------------------------------
    print("1. Limpieza...")
    filas = []
    for nombre, texto in corpus.items():
        num = int(nombre.split("_")[-1])
        filas.append({"num_directriz": num, "documento": nombre, **limpiar_documento(texto)})
    documentos = pd.DataFrame(filas)

    # 2. Valores faltantes --------------------------------------------------------
    print("2. Valores faltantes...")
    sin_texto = ~documentos["texto_limpio"].map(tiene_texto_suficiente)
    documentos.loc[sin_texto, "texto_limpio"] = None
    antes = reporte_faltantes(documentos, COLUMNAS_FALTANTES)

    documentos["texto_reextraido"] = False
    if args.reextraer_ocr:
        for i in documentos.index[sin_texto]:
            nombre = documentos.at[i, "documento"]
            print(f"   OCR a {nombre} (sin texto suficiente)")
            texto = reextraer_con_ocr(pdf_dir / f"{nombre}.pdf", text_dir / f"{nombre}.txt")
            if texto is None:
                continue
            limpio = limpiar_documento(texto)
            if tiene_texto_suficiente(limpio["texto_limpio"]):
                for columna, valor in limpio.items():
                    if columna == "texto_limpio" or pd.isna(documentos.at[i, columna]):
                        documentos.at[i, columna] = valor
                documentos.at[i, "texto_reextraido"] = True
                fila = metadatos["num_directriz"] == documentos.at[i, "num_directriz"]
                metadatos.loc[fila, ["metodo_extraccion", "num_caracteres"]] = ["ocr", len(texto)]
        metadatos.to_csv(args.raw_dir / "documentos.csv", index=False, encoding="utf-8")

    documentos = imputar_titulos(documentos)
    documentos["texto_disponible"] = documentos["texto_limpio"].notna()
    despues = reporte_faltantes(documentos, COLUMNAS_FALTANTES)

    # Preámbulo común a todas las directrices (se calcula con los textos ya completos).
    disponibles = documentos["texto_disponible"]
    repetidas = lineas_repetidas(documentos.loc[disponibles, "texto_limpio"].tolist())
    documentos.loc[disponibles, "texto_limpio"] = documentos.loc[disponibles, "texto_limpio"].map(
        lambda t: quitar_lineas_repetidas(t, repetidas)
    )
    print(f"   {len(repetidas)} líneas de preámbulo común eliminadas")

    # 3. Transformación -----------------------------------------------------------
    print("3. Transformación...")
    chunks = []
    for _, doc in documentos[disponibles].iterrows():
        for j, frag in enumerate(fragmentar_por_secciones(doc["texto_limpio"])):
            tokens = tokens_lexicos(frag["texto"], lematizar=not args.sin_lemas)
            chunks.append({
                "chunk_id": f"{doc['documento']}#{j}",
                "num_directriz": doc["num_directriz"],
                "documento": doc["documento"],
                "titulo": doc["titulo"],
                "titulo_seccion": frag["titulo_seccion"],
                "texto": unir_lineas(frag["texto"]),
                "tokens": " ".join(tokens),
                "num_tokens": len(tokens),
            })
    chunks = pd.DataFrame(chunks)

    tokens_doc = chunks.groupby("documento")["tokens"].apply(lambda s: " ".join(s).split())
    documentos["num_palabras"] = documentos["texto_limpio"].map(
        lambda t: len(t.split()) if isinstance(t, str) else 0
    )
    documentos["num_palabras_unicas"] = documentos["documento"].map(
        lambda d: len(set(tokens_doc.get(d, [])))
    )
    documentos["num_chunks"] = documentos["documento"].map(chunks["documento"].value_counts()).fillna(0).astype(int)
    documentos["texto_limpio"] = documentos["texto_limpio"].map(
        lambda t: unir_lineas(t) if isinstance(t, str) else t
    )

    documentos = documentos.merge(
        metadatos[["num_directriz", "num_paginas", "metodo_extraccion", "url_fuente"]],
        on="num_directriz", how="left",
    ).sort_values("num_directriz")

    # Salidas ---------------------------------------------------------------------
    args.salida.mkdir(parents=True, exist_ok=True)
    documentos.to_csv(args.salida / "documentos.csv", index=False, encoding="utf-8")
    chunks.to_csv(args.salida / "chunks.csv", index=False, encoding="utf-8")
    reporte = pd.concat({"antes": antes, "despues": despues}, axis=1)
    reporte.to_csv(args.salida / "faltantes.csv", encoding="utf-8")

    print("\nValores faltantes (antes -> después del tratamiento):")
    print(reporte.to_string())
    excluidos = documentos.loc[~documentos["texto_disponible"], "documento"].tolist()
    if excluidos:
        print(f"\n! Sin texto (excluidos de la búsqueda): {', '.join(excluidos)}")
        print("  Instale Tesseract y corra con --reextraer-ocr para recuperarlos.")
    print(f"\n✅ {int(disponibles.sum())} documentos procesados, {len(chunks)} fragmentos")
    print(f"   Salidas: {args.salida}")


if __name__ == "__main__":
    main()
