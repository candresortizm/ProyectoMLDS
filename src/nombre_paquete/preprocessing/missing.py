"""Manejo de valores faltantes.

En un corpus de texto los "valores faltantes" son:

* **Texto faltante o insuficiente**: un PDF escaneado del que no se extrajo
  texto (se corrió sin OCR, o el PDF tenía solo la capa de pies de página).
  Se detecta midiendo el texto útil que queda después de la limpieza. Se
  corrige volviendo a extraer el texto con OCR; si no es posible, el
  documento se marca con ``texto_disponible = False`` y se excluye de los
  índices de búsqueda (no se inventa texto).
* **Metadatos faltantes**: número, título y fecha de expedición se leen del
  encabezado. Si el título no aparece (p. ej. la Directriz 15 no tiene título
  explícito) se imputa con el título de referencia que definió el equipo, y
  se deja constancia en ``titulo_imputado``. La fecha no se imputa: se deja
  vacía y se reporta.
* **Fragmentos vacíos**: secciones que quedan sin contenido después de la
  limpieza se descartan; las secciones sin título reciben ``PREÁMBULO``.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

# Debajo de este número de caracteres útiles el documento se considera sin texto.
# La directriz más corta tiene ~1.500 caracteres de cuerpo; un PDF escaneado
# leído sin OCR deja solo pies de página o restos de tablas (< 700).
MIN_CARACTERES_UTILES = 1000

# Títulos de referencia (revisados a mano por el equipo) para imputar faltantes.
TITULOS_REFERENCIA = {
    1: "Solicitud de conceptos técnicos",
    2: "Adquisición de licencias específicas",
    3: "Actualización sistema operativo Windows y herramienta Office",
    4: "Análisis de viabilidad para la adquisición y/o desarrollo de soluciones informáticas",
    5: "Adquisición de servidores",
    6: "Desarrollo y/o implementación de soluciones informáticas para la gestión de información",
    7: "Mantenimiento y soporte de soluciones informáticas",
    8: "Acuerdos de niveles de servicio (ANS)",
    9: "Soluciones para la gestión unificada de amenazas a la seguridad de las redes de datos",
    10: "Uso de software libre",
    11: "Concepto técnico para la selección de contratistas de informática y comunicaciones",
    12: "Servicio de telefonía",
    13: "Actualización sistema operativo Windows desktop",
    14: "Mantenimiento de cableado estructurado, ampliaciones, diseños y nuevos proyectos",
    15: "Nivel de obsolescencia de equipos de cómputo",
    16: "Política de seguridad informática y de la información para backups y recuperaciones",
    17: "Implementación de aplicaciones móviles",
    18: "Licenciamiento de software para la Universidad",
    19: "Adquisiciones e implementaciones del sistema EasyPOS para puntos de venta",
    20: "Carné institucional",
    21: "Renting de equipos de cómputo",
    22: "Control de acceso",
    23: "Elementos tecnológicos para la plataforma de comunicaciones unificadas",
    24: "Aulas híbridas",
    25: "Compra de equipos de cómputo, impresoras y escáner",
}

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
    "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}


def extraer_fecha(encabezado: str) -> pd.Timestamp | None:
    """Fecha de expedición escrita como ``01 DE OCTUBRE DE 2024``."""
    match = re.search(r"(\d{1,2})\s+DE\s+([A-ZÁÉÍÓÚ]+)\s+DE\s+(\d{4})", encabezado, re.IGNORECASE)
    if match is None or match.group(2).lower() not in MESES:
        return None
    dia, mes, anio = int(match.group(1)), MESES[match.group(2).lower()], int(match.group(3))
    return pd.Timestamp(year=anio, month=mes, day=dia)


def extraer_titulo(encabezado: str) -> str | None:
    """Título que sigue a la última ``DIRECTRIZ TÉCNICA No. NN`` del encabezado.

    Aparece con comillas (``No. 10 "USO DE SOFTWARE LIBRE"``), con guion
    (``No. 12 - SERVICIO DE TELEFONÍA``) o partido en varias líneas.
    """
    matches = list(re.finditer(r"DIRECTRIZ\s+T[ÉE]CNICA\s+No\.?\s*\d+", encabezado, re.IGNORECASE))
    if not matches:
        return None
    resto = encabezado[matches[-1].end() :]
    resto = re.split(r"^\s*(?:PARA|DE|FECHA):", resto, flags=re.MULTILINE)[0]
    resto = re.sub(r"^\s*DE\s+\d{4}\b", "", resto, flags=re.IGNORECASE)  # "No. 13 de 2024 - TÍTULO"
    titulo = re.sub(r"\s+", " ", resto).strip(" \"'-:.\n")
    if len(titulo) < 3:
        return None
    return " ".join(NOMBRES_PROPIOS.get(p, p) for p in titulo.capitalize().split())


# Palabras que conservan su forma al pasar el título de MAYÚSCULAS a oración.
NOMBRES_PROPIOS = {
    p.lower(): p
    for p in ["Windows", "Office", "EasyPOS", "Universidad", "Nacional", "Colombia",
              "ANS", "TI", "TIC", "(ANS)", "PC's"]
}


def extraer_metadatos(encabezado: str) -> dict:
    """Título y fecha de expedición leídos del encabezado (``None`` si faltan)."""
    return {"titulo": extraer_titulo(encabezado), "fecha_expedicion": extraer_fecha(encabezado)}


def tiene_texto_suficiente(texto_limpio: str, minimo: int = MIN_CARACTERES_UTILES) -> bool:
    """Indica si después de la limpieza queda texto útil."""
    return len(texto_limpio or "") >= minimo


def reextraer_con_ocr(pdf: Path, destino_txt: Path) -> str | None:
    """Vuelve a extraer el texto de un PDF forzando OCR. ``None`` si no hay OCR."""
    from nombre_paquete.database import extraer_texto

    try:
        texto, _ = extraer_texto(pdf, forzar_ocr=True)
    except Exception as error:  # Tesseract o Poppler no instalados
        print(f"! No se pudo aplicar OCR a {pdf.name}: {error}")
        return None
    destino_txt.write_text(texto, encoding="utf-8")
    return texto


def imputar_titulos(documentos: pd.DataFrame) -> pd.DataFrame:
    """Completa los títulos faltantes con ``TITULOS_REFERENCIA``."""
    documentos = documentos.copy()
    faltante = documentos["titulo"].isna()
    documentos["titulo_imputado"] = faltante
    documentos.loc[faltante, "titulo"] = documentos.loc[faltante, "num_directriz"].map(TITULOS_REFERENCIA)
    return documentos


def reporte_faltantes(documentos: pd.DataFrame, columnas: list[str]) -> pd.DataFrame:
    """Cantidad y porcentaje de valores faltantes por columna."""
    faltantes = documentos[columnas].isna().sum()
    return pd.DataFrame(
        {"faltantes": faltantes, "porcentaje": (100 * faltantes / len(documentos)).round(1)}
    )
