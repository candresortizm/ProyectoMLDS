# Reporte del Modelo Final

## Resumen ejecutivo

El modelo seleccionado para desplegar es **multilingual-e5-small** en ONNX cuantizado, usado solo (sin fusión con BM25). Sobre 50 consultas pone la directriz correcta en el primer lugar en el 86 % de los casos (HR@1), entre las tres primeras en el 96 % y obtiene MRR = 0,906.

Es el mejor de los modelos medidos y usa 489 MB de memoria como máximo, frente a 4 GB de pico de Jina v2 es, lo que permite desplegarlo en un servicio gratuito. Su ventaja sobre Jina (HR@1 = 0,80), BM25 (0,74) y MiniLM (0,74) **no es estadísticamente significativa** con 50 consultas (McNemar, p = 0,38, 0,07 y 0,11); frente a Doc2Vec (0,46) sí lo es (p < 0,001).

## Descripción del problema

Las dependencias de la Universidad no encuentran con facilidad la información de las Directrices Técnicas de la DNED. Se busca que, ante una pregunta en lenguaje natural, el sistema devuelva la directriz y los fragmentos que la responden (ver [`project_charter.md`](../business_understanding/project_charter.md)). El corpus son 25 directrices divididas en 142 fragmentos (*chunks*).

## Extracción de características

| Técnica | Dónde |
| --- | --- |
| Limpieza del OCR y fragmentado por secciones (ventanas de ≤ 200 palabras) | `src/rag_dned/preprocessing/` |
| Filtro de chunks con menos de 5 tokens | `preparar_chunks` |
| Título de la directriz antepuesto a cada chunk | `preparar_chunks` |
| Tokens léxicos sin *stopwords* y lematizados (BM25 y Doc2Vec) | `transformation.py` |
| Ventanas solapadas de ≤ 120 tokens y promedio de sus vectores (MiniLM) | `src/rag_dned/models/minilm.py` |
| Prefijos `query:` y `passage:` (e5) | `src/rag_dned/models/e5.py` |
| Tokens simples sin tildes ni *stopwords*, recortados a 6 letras (híbrido) | `src/rag_dned/rag/hibrido.py` |

## Descripción del modelo

**multilingual-e5-small** (Wang et al., 2024) es un transformador preentrenado para recuperación, con vectores de 384 dimensiones y secuencias de hasta 512 tokens, así que los chunks entran completos. Cada chunk se codifica como `passage: <título>. <texto>` y cada pregunta como `query: <pregunta>`. Se usa sin ajuste fino, con `onnxruntime` y sin `torch` (archivo del modelo de ~120 MB). La similitud es el coseno y cada directriz se califica por su mejor chunk.

**Híbrido (opcional).** Suma las posiciones de cada chunk en el ranking semántico y en el de BM25 con *reciprocal rank fusion* (Cormack et al., 2009), k = 60.

### MiniLM, el otro candidato ligero

MiniLM (Reimers y Gurevych, 2020; Wang et al., 2020) es un transformador preentrenado y destilado que produce vectores de 384 dimensiones en más de 50 idiomas. Se usa sin ajuste fino, con `onnxruntime` y sin `torch` (archivo del modelo de ~120 MB). La similitud es el coseno y cada directriz se califica por su mejor chunk.

El modelo se entrenó con secuencias de 128 tokens, pero la mediana de los chunks es de 255 y 118 de 142 pasan de 128. Variantes medidas durante la selección (exploración con el mismo conjunto de consultas):

| Variante de MiniLM (ONNX cuantizado) | HR@1 | MRR |
| --- | --- | --- |
| Truncar a 128 tokens | 0,66 | 0,752 |
| Ampliar a 512 tokens | 0,56 | 0,690 |
| **Ventanas, promedio por chunk (elegida)** | **0,74** | **0,829** |

La versión sin cuantizar (PyTorch y ONNX, truncando a 128) obtuvo HR@1 = 0,68 y MRR = 0,772: cuantizar cuesta poco.

## Evaluación del modelo

### Metodología

* 50 consultas etiquetadas, dos por directriz (una literal y una parafraseada): [`scripts/evaluation/consultas.csv`](../../scripts/evaluation/consultas.csv).
* Cada consulta se compara contra **todos** los chunks.
* **Nivel directriz** (principal): hay una directriz correcta por consulta, así que Recall@k = HR@k.
* **Nivel chunk** (complementario): todos los chunks de la directriz correcta se cuentan como relevantes.
* Métricas: Recall@k, MRR@k, nDCG@k (Järvelin y Kekäläinen, 2002) y HR@k.
* Referencias: **BM25** (búsqueda léxica, Robertson y Zaragoza, 2009) y **Doc2Vec** (línea base entrenada).

Se reproduce con `uv run python scripts/evaluation/main.py`; las cifras completas quedan en `scripts/evaluation/resultados/`.

### Resultados por directriz

| Modelo | HR@1 | Recall@3 | Recall@5 | Recall@10 | MRR | nDCG@5 | nDCG@10 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BM25 | 0,74 | 0,86 | 0,92 | 0,94 | 0,808 | 0,831 | 0,838 |
| Doc2Vec | 0,46 | 0,68 | 0,82 | 0,94 | 0,610 | 0,647 | 0,686 |
| MiniLM | 0,74 | 0,92 | 0,96 | 0,98 | 0,829 | 0,859 | 0,865 |
| MiniLM + BM25 | 0,84 | 0,92 | 0,96 | 0,98 | 0,890 | 0,904 | 0,911 |
| **e5-small** | **0,86** | **0,96** | **0,96** | **1,00** | **0,906** | **0,915** | **0,929** |
| e5-small + BM25 | 0,82 | 0,94 | 0,96 | 0,98 | 0,879 | 0,896 | 0,904 |
| Jina v2 es | 0,80 | 0,96 | 0,98 | 1,00 | 0,885 | 0,907 | 0,914 |

### Resultados por chunk

| Modelo | Recall@5 | Recall@10 | MRR | nDCG@5 | nDCG@10 |
| --- | --- | --- | --- | --- | --- |
| BM25 | 0,557 | 0,687 | 0,798 | 0,671 | 0,690 |
| Doc2Vec | 0,400 | 0,571 | 0,588 | 0,469 | 0,513 |
| MiniLM | 0,590 | 0,685 | 0,811 | 0,696 | 0,699 |
| MiniLM + BM25 | 0,599 | 0,754 | 0,884 | 0,734 | 0,764 |
| **e5-small** | **0,644** | **0,788** | **0,898** | **0,785** | **0,809** |
| e5-small + BM25 | 0,636 | 0,773 | 0,872 | 0,767 | 0,781 |
| Jina v2 es | 0,661 | 0,805 | 0,874 | 0,783 | 0,803 |

### Por tipo de consulta (HR@1 / HR@3)

| Modelo | Literales | Parafraseadas |
| --- | --- | --- |
| BM25 | 0,92 / 1,00 | 0,56 / 0,72 |
| Doc2Vec | 0,64 / 0,92 | 0,28 / 0,44 |
| MiniLM | 0,96 / 1,00 | 0,52 / 0,84 |
| MiniLM + BM25 | 1,00 / 1,00 | 0,68 / 0,84 |
| **e5-small** | **1,00 / 1,00** | **0,72 / 0,92** |
| e5-small + BM25 | 1,00 / 1,00 | 0,64 / 0,88 |
| Jina v2 es | 0,96 / 1,00 | 0,64 / 0,92 |

### Recursos

Medidos en un proceso de Python en CPU (Windows), sin la interfaz web.

| Modelo | Memoria pico | Memoria al final | Consulta |
| --- | --- | --- | --- |
| Doc2Vec | 385 MB | 378 MB | 66 ms |
| MiniLM | 490 MB | 475 MB | 7 ms |
| **e5-small** | **489 MB** | **474 MB** | **10 ms** |
| Jina v2 es | 4050 MB | 1010 MB | 198 ms |

### Análisis

* e5-small acierta en el primer lugar 43 de 50 consultas: las 25 literales y 18 de las 25 parafraseadas.
* El híbrido ayuda a MiniLM (HR@1 de 0,74 a 0,84) pero no a e5-small (de 0,86 a 0,82; 4 consultas a favor de e5 solo y 2 del híbrido, p = 0,69). Por eso queda desactivado por defecto.
* Las métricas no lo recogen todo: ante *"¿Puedo instalar Linux en los equipos?"*, e5-small solo pone primero la Directriz 25 (compra de equipos) y el híbrido pone primero la correcta, la No. 10 (software libre).

## Conclusiones y recomendaciones

* Desplegar e5-small mostrando **tres** resultados (HR@3 = 0,96).
* Reconsiderar el híbrido (`--hibrido`) cuando haya preguntas reales de usuarios, sobre todo si usan siglas o nombres exactos.
* Antes de desplegar, medir la memoria de la aplicación completa (interfaz y ChromaDB incluidos).

### Limitaciones

* Las 50 consultas las redactó el equipo y se usaron también para elegir la configuración (título antepuesto, ventanas, modelo e híbrido). Las cifras son optimistas; conviene validar con preguntas reales de usuarios.
* Cada consulta tiene una sola directriz correcta, aunque algunas directrices se solapan.
* No hay anotación de qué chunk responde cada consulta.
* Doc2Vec dio HR@1 = 0,46 en esta evaluación (Windows) frente a 0,52 en el notebook (macOS); la causa no se ha verificado. Jina reproduce el 0,80 del notebook.

## Referencias

Cormack, G. V., Clarke, C. L. A. y Büttcher, S. (2009). Reciprocal rank fusion outperforms Condorcet and individual rank learning methods. En *Proceedings of SIGIR 2009* (pp. 758–759). https://doi.org/10.1145/1571941.1572114

Järvelin, K. y Kekäläinen, J. (2002). Cumulated gain-based evaluation of IR techniques. *ACM Transactions on Information Systems, 20*(4), 422–446. https://doi.org/10.1145/582415.582418

Reimers, N. y Gurevych, I. (2020). Making monolingual sentence embeddings multilingual using knowledge distillation. En *Proceedings of EMNLP 2020* (pp. 4512–4525). https://doi.org/10.18653/v1/2020.emnlp-main.365

Robertson, S. y Zaragoza, H. (2009). The probabilistic relevance framework: BM25 and beyond. *Foundations and Trends in Information Retrieval, 3*(4), 333–389. https://doi.org/10.1561/1500000019

Wang, W., Wei, F., Dong, L., Bao, H., Yang, N. y Zhou, M. (2020). *MiniLM: Deep self-attention distillation for task-agnostic compression of pre-trained transformers* [Preprint]. arXiv. https://doi.org/10.48550/arXiv.2002.10957

Wang, L., Yang, N., Huang, X., Yang, L., Majumder, R. y Wei, F. (2024). *Multilingual E5 text embeddings: A technical report* [Preprint]. arXiv. https://doi.org/10.48550/arXiv.2402.05672
