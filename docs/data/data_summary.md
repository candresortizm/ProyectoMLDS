# Reporte de Datos

Resultados del análisis exploratorio (`scripts/eda/eda.ipynb`) sobre los 25 textos de `data/raw/text/`, sin preprocesamiento. Como el proyecto es de búsqueda semántica (RAG) y no hay variables tabulares ni variable objetivo, el análisis se centra en la composición gramatical, la longitud de las palabras y los temas de cada documento (con spaCy `es_core_news_sm` y nubes de palabras).

## Resumen general de los datos

| Medida | Valor |
| --- | --- |
| Documentos | 25, en español |
| Páginas | 88 (2 a 8 por documento) |
| Caracteres | 202.035 |
| Palabras (sin puntuación ni espacios) | 31.196; media 1248 y mediana 1080 por documento |
| Más corto / más largo | No. 17 (541 palabras) / No. 18 (3188 palabras) |

La longitud es muy desigual: el documento más largo tiene casi seis veces las palabras del más corto.

**Palabras por documento:**

| No. | Palabras |
| --- | --- |
| 1 | 823 |
| 2 | 1092 |
| 3 | 1080 |
| 4 | 1298 |
| 5 | 648 |
| 6 | 705 |
| 7 | 1944 |
| 8 | 552 |
| 9 | 1259 |
| 10 | 870 |
| 11 | 763 |
| 12 | 1022 |
| 13 | 1212 |
| 14 | 1159 |
| 15 | 1000 |
| 16 | 2539 |
| 17 | 541 |
| 18 | 3188 |
| 19 | 970 |
| 20 | 2024 |
| 21 | 1515 |
| 22 | 2240 |
| 23 | 596 |
| 24 | 1389 |
| 25 | 767 |
| **Total** | **31.196** |

## Resumen de calidad de los datos

No hay documentos vacíos ni duplicados. Los problemas están dentro del texto:

- **Preámbulo repetido:** las 25 directrices empiezan con el mismo texto institucional (creación de la DNED, resoluciones y lista de dependencias). Es cerca del **29 % de los caracteres** del corpus y llega al 66 % en las No. 8 y 17.
- **Palabras partidas por guion:** 724 líneas terminan en guion (p. ej. "DE-" / "PENDENCIAS").
- **Errores del OCR:** "TI" aparece como "Tl", hay letras sueltas sin sentido y algunas URLs quedaron partidas.

## Composición gramatical y longitud de palabras

- **Categorías:** sustantivos 21 %, preposiciones 20 %, nombres propios 18 %, determinantes 13 %, adjetivos 7,5 % y verbos 5 %. El estilo es nominal, típico de textos normativos. Los nombres propios salen inflados por las palabras en mayúscula (títulos y dependencias).
- **Longitud:** la distribución tiene dos picos. El primero está en 2 letras (27 %, palabras funcionales como *de*, *la*) y el segundo en 7–8 letras (palabras con contenido como *software*, *servicio*).
- Las No. 20 (Carné) y No. 24 (Aulas híbridas) tienen muchos números (11 % y 8 %) porque incluyen especificaciones técnicas.

## Temas por documento

Según las nubes de palabras, los términos principales coinciden con el título de cada directriz, así que el vocabulario sí distingue los temas. Además:

- La **No. 15**, que no tiene título, trata de la **obsolescencia de equipos de cómputo**.
- Hay temas que se solapan entre directrices: Windows (No. 3 y 13), licenciamiento (No. 2, 10 y 18), equipos de cómputo (No. 15, 21 y 25) y audio/video (No. 1, 23 y 24).
- En los documentos cortos la nube está dominada por las palabras del preámbulo (*Sección*, *Ubicada*, *ADSCRITAS*).

## Implicaciones para el preprocesamiento

1. Quitar el preámbulo común antes de indexar.
2. Unir las palabras partidas por guion y corregir "Tl" → "TI".
3. Fragmentar por secciones, porque la longitud de los documentos es muy desigual.
4. Eliminar *stopwords* y normalizar mayúsculas, pero conservar los números y términos técnicos (MIFARE, EasyPos, versiones de Windows).

*Las cifras del preámbulo, los guiones y el OCR se calcularon aparte sobre `data/raw/text/`; el resto sale del notebook.*
