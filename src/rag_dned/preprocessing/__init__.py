"""Procesamiento del corpus: limpieza, manejo de faltantes y transformación."""

from .cleaning import (
    corregir_grafia,
    limpiar_texto,
    lineas_repetidas,
    quitar_lineas_repetidas,
    separar_encabezado,
)
from .missing import (
    TITULOS_REFERENCIA,
    extraer_metadatos,
    imputar_titulos,
    reextraer_con_ocr,
    reporte_faltantes,
    tiene_texto_suficiente,
)
from .transformation import fragmentar_por_secciones, normalizar, tokens_lexicos, unir_lineas, stopwords_es

__all__ = [
    "corregir_grafia",
    "limpiar_texto",
    "lineas_repetidas",
    "quitar_lineas_repetidas",
    "separar_encabezado",
    "TITULOS_REFERENCIA",
    "extraer_metadatos",
    "imputar_titulos",
    "reextraer_con_ocr",
    "reporte_faltantes",
    "tiene_texto_suficiente",
    "fragmentar_por_secciones",
    "normalizar",
    "tokens_lexicos",
    "unir_lineas",
    "stopwords_es"
]
