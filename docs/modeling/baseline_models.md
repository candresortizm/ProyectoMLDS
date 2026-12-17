# Reporte del Modelo Baseline

Este documento resume los resultados del modelo baseline del sistema de búsqueda semántica sobre las Directrices Técnicas de la DNED. El código y los resultados completos están en [`scripts/training/modelamiento.ipynb`](../../scripts/training/modelamiento.ipynb).

## Descripción del modelo

El baseline es un modelo **Doc2Vec** (Le y Mikolov, 2014), implementado con `gensim` (Řehůřek y Sojka, 2010) en la variante PV-DBOW con `dbow_words=1`, entrenado sobre los 142 fragmentos (*chunks*) de las 25 directrices. Aprende un vector de 100 dimensiones por chunk. Para buscar, convierte la consulta en un vector con `infer_vector` y la compara con todos los chunks mediante similitud coseno. Devuelve el **chunk más similar** y un **ranking de directrices**, en el que cada directriz se califica por la similitud de su mejor chunk.

Parámetros: `vector_size=100`, `window=5`, `min_count=2`, `epochs=200`, `negative=5` y `seed=42`. El modelo es determinista: cada ejecución da los mismos resultados.

## Variables de entrada

- **`tokens_modelo`**: el título de la directriz antepuesto a los tokens léxicos del chunk (en minúsculas, sin *stopwords* y lematizados con spaCy). Sale de `data/processed/chunks.csv`, que genera `scripts/preprocessing/main.py`.
- **Consulta**: texto libre, normalizado con la misma función `tokens_lexicos` que se usa para los chunks.

## Variable objetivo

No hay variable objetivo de entrenamiento: Doc2Vec es no supervisado. Para la evaluación, cada una de las 50 consultas lleva anotada la **directriz correcta** (`num_directriz`). Hay dos consultas por directriz: una *literal*, con vocabulario del documento, y otra *parafraseada*, redactada como la escribiría un usuario.

## Evaluación del modelo

### Métricas de evaluación

- **HR@k (hit rate)**: proporción de consultas en las que la directriz correcta aparece entre las *k* primeras (k = 1, 3, 5). HR@1 equivale a que el chunk más similar pertenezca a la directriz correcta.
- **MRR (Mean Reciprocal Rank)** (Voorhees, 2000): promedio de 1/rank de la directriz correcta. Premia que quede en las primeras posiciones.

Como referencia, un buscador aleatorio obtendría HR@1 = 0,04 y HR@5 = 0,20.

### Resultados de evaluación

| Consultas | HR@1 | HR@3 | HR@5 | MRR |
| --- | --- | --- | --- | --- |
| Todas (50) | 0,52 | 0,74 | 0,78 | 0,647 |
| Literales (25) | 0,72 | 0,96 | 0,96 | 0,827 |
| Parafraseadas (25) | 0,32 | 0,52 | 0,60 | 0,467 |
| *Todas, sin título antepuesto* | *0,40* | *0,62* | *0,74* | *0,556* |
| *Jina v2 es (preentrenado), para comparar* | *0,80* | *0,96* | *0,98* | *0,881* |
| *MiniLM (ONNX), para comparar* | *0,76* | *0,88* | *0,96* | *0,837* |
| *e5-small (ONNX, desplegado), para comparar* | *0,82* | *0,92* | *0,94* | *0,877* |

Las filas de MiniLM y e5-small salen de la sección 8 del notebook, con el mismo código que usa la app. En el índice desplegado (`app/datos/`), e5-small obtiene HR@1 = 0,88; la diferencia se debe a los datos y al equipo en que se generaron los vectores (sección 8.1).

### Referencia léxica BM25

El charter define la búsqueda léxica como la referencia a superar. Con las mismas 50 consultas (`scripts/evaluation/main.py`):

| Modelo | HR@1 | HR@3 | HR@5 | MRR |
| --- | --- | --- | --- | --- |
| BM25 | 0,74 | 0,86 | 0,92 | 0,808 |
| Doc2Vec | 0,46 | 0,68 | 0,82 | 0,610 |

BM25 supera con claridad a Doc2Vec (14 consultas a favor y 0 en contra, p < 0,001), así que es la referencia exigente para los modelos finales ([`model_report.md`](model_report.md)). Las cifras de Doc2Vec difieren de las de la tabla anterior, obtenidas en otro equipo.

## Análisis de los resultados

**Fortalezas**
- Supera con claridad al azar: acierta la directriz en el primer lugar en 26 de las 50 consultas.
- Funciona bien con consultas literales (HR@3 = 0,96): cuando el usuario usa los términos de la directriz, casi siempre la encuentra.
- Es liviano: entrena en unos 3 segundos en CPU y no depende de modelos externos.

**Debilidades**
- **Depende del vocabulario literal.** Con consultas parafraseadas, el HR@1 cae a 0,32. De las 11 consultas en las que deja la respuesta correcta después del quinto lugar, 10 son parafraseadas.
- **Corpus muy pequeño para aprender significado.** Con 142 chunks y unas 1.000 palabras de vocabulario, el modelo ignora al inferir las palabras que no vio en el entrenamiento, como *app*, *celulares* o *firewall*.
- **Le afectan las directrices largas y el ruido del OCR.** Las directrices No. 24 (13 chunks) y No. 20 (10 chunks) son las que más se cuelan por error en el primer lugar, 5 veces cada una.
- **Su espacio de embeddings separa peor las directrices.** Solo el 63 % de los chunks tienen como vecino más cercano otro chunk de su misma directriz, frente al 82 % de e5-small y el 85 % de Jina (sección 8.3 del notebook).
- Anteponer el título de la directriz le ayudó (HR@1 pasó de 0,40 a 0,52), pero la mejora fue mayor en las consultas literales.

## Conclusiones

El baseline Doc2Vec cumple su función como línea base: supera al azar y funciona aceptablemente cuando la consulta comparte palabras con la directriz. Sin embargo, su dependencia del vocabulario literal lo hace poco útil frente a preguntas de usuarios reales. El modelo ganador, **multilingual-e5-small** (Wang et al., 2024) en ONNX cuantizado, lo supera en el primer lugar por 30 puntos (HR@1 = 0,82 frente a 0,52): acierta 15 consultas que Doc2Vec falla y ninguna en sentido contrario (McNemar, p < 0,001). Jina v2 es (Günther et al., 2023; Mohr et al., 2024) logra un desempeño equivalente (HR@1 = 0,80; 16 contra 2 frente a Doc2Vec, p ≈ 0,001), pero necesita ~4 GB de memoria; e5-small cabe en un servicio gratuito y es el modelo desplegado (ver [`model_report.md`](model_report.md)). Para mejorar el baseline harían falta más texto de entrenamiento o un mejor fragmentado; con este tamaño de corpus su margen de mejora es limitado.

## Referencias

Günther, M., Ong, J., Mohr, I., Abdessalem, A., Abel, T., Akram, M. K., Guzman, S., Mastrapas, G., Sturua, S., Wang, B., Werk, M., Wang, N. y Xiao, H. (2023). *Jina Embeddings 2: 8192-token general-purpose text embeddings for long documents* [Preprint]. arXiv. https://doi.org/10.48550/arXiv.2310.19923

Le, Q. y Mikolov, T. (2014). Distributed representations of sentences and documents. En E. P. Xing y T. Jebara (Eds.), *Proceedings of the 31st International Conference on Machine Learning* (Vol. 32, pp. 1188–1196). PMLR. https://proceedings.mlr.press/v32/le14.html

Mohr, I., Krimmel, M., Sturua, S., Akram, M. K., Koukounas, A., Günther, M., Mastrapas, G., Ravishankar, V., Fontanals Martínez, J., Wang, F., Liu, Q., Yu, Z., Fu, J., Ognawala, S., Guzman, S., Wang, B., Werk, M., Wang, N. y Xiao, H. (2024). *Multi-task contrastive learning for 8192-token bilingual text embeddings* [Preprint]. arXiv. https://doi.org/10.48550/arXiv.2402.17016

Řehůřek, R. y Sojka, P. (2010). Software framework for topic modelling with large corpora. En *Proceedings of the LREC 2010 Workshop on New Challenges for NLP Frameworks* (pp. 46–50). ELRA. https://is.muni.cz/publication/884893/en

Voorhees, E. M. (2000). The TREC-8 question answering track report. En E. M. Voorhees y D. K. Harman (Eds.), *The Eighth Text REtrieval Conference (TREC-8)* (NIST Special Publication 500-246, pp. 77–82). National Institute of Standards and Technology. https://trec.nist.gov/pubs/trec8/t8_proceedings.html

Wang, L., Yang, N., Huang, X., Yang, L., Majumder, R. y Wei, F. (2024). *Multilingual E5 text embeddings: A technical report* [Preprint]. arXiv. https://doi.org/10.48550/arXiv.2402.05672
