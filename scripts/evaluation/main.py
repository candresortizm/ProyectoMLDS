"""Evalúa un modelo de embeddings Jina v2.

El CSV debe tener una fila por par consulta-documento y las columnas
indicadas por --query-col, --document-col y --relevance-col. Los documentos
relevantes deben tener relevance > 0.

Ejemplo:
	python main.py --model ruta/al/modelo --data evaluation.csv
"""

import argparse
import csv
import json
import sys
from collections import defaultdict

import numpy as np
from sentence_transformers import SentenceTransformer


def load_pairs(path, query_col, document_col, relevance_col):
	"""Carga pares consulta-documento desde un CSV."""
	groups = defaultdict(list)
	with open(path, "r", encoding="utf-8-sig", newline="") as csv_file:
		reader = csv.DictReader(csv_file)
		required = {query_col, document_col, relevance_col}
		missing = required.difference(reader.fieldnames or [])
		if missing:
			raise ValueError(f"Faltan columnas en el CSV: {', '.join(sorted(missing))}")

		for line_number, row in enumerate(reader, start=2):
			query = (row[query_col] or "").strip()
			document = (row[document_col] or "").strip()
			if not query or not document:
				continue
			try:
				relevance = float(row[relevance_col])
			except (TypeError, ValueError) as exc:
				raise ValueError(
					f"Relevancia inválida en la línea {line_number}: {row[relevance_col]!r}"
				) from exc
			groups[query].append((document, relevance))

	if not groups:
		raise ValueError("El CSV no contiene pares consulta-documento válidos.")
	return groups


def evaluate(model, groups, batch_size, ks):
	"""Calcula Recall@k, MRR@k y nDCG@k por consulta."""
	queries = list(groups)
	documents = [document for query in queries for document, _ in groups[query]]
	query_embeddings = model.encode(
		queries, batch_size=batch_size, convert_to_numpy=True,
		normalize_embeddings=True, show_progress_bar=True,
	)
	document_embeddings = model.encode(
		documents, batch_size=batch_size, convert_to_numpy=True,
		normalize_embeddings=True, show_progress_bar=True,
	)

	scores = {}
	offset = 0
	for query in queries:
		entries = groups[query]
		count = len(entries)
		similarities = document_embeddings[offset:offset + count] @ query_embeddings[
			queries.index(query)
		]
		ranked = np.argsort(-similarities)
		scores[query] = (entries, ranked)
		offset += count

	metrics = {}
	for k in ks:
		recalls, reciprocal_ranks, ndcgs = [], [], []
		for entries, ranking in scores.values():
			relevant_count = sum(relevance > 0 for _, relevance in entries)
			if not relevant_count:
				continue

			top = ranking[:k]
			gains = np.array([entries[index][1] for index in top], dtype=float)
			relevant_ranks = [rank + 1 for rank, index in enumerate(top)
							  if entries[index][1] > 0]
			recalls.append(sum(gain > 0 for gain in gains) / relevant_count)
			reciprocal_ranks.append(1.0 / relevant_ranks[0] if relevant_ranks else 0.0)

			discounts = 1.0 / np.log2(np.arange(2, len(gains) + 2))
			dcg = float(np.sum((np.power(2.0, gains) - 1.0) * discounts))
			ideal = sorted((relevance for _, relevance in entries), reverse=True)[:k]
			ideal_discounts = 1.0 / np.log2(np.arange(2, len(ideal) + 2))
			idcg = float(np.sum((np.power(2.0, ideal) - 1.0) * ideal_discounts))
			ndcgs.append(dcg / idcg if idcg else 0.0)

		metrics[f"recall@{k}"] = float(np.mean(recalls)) if recalls else 0.0
		metrics[f"mrr@{k}"] = float(np.mean(reciprocal_ranks)) if reciprocal_ranks else 0.0
		metrics[f"ndcg@{k}"] = float(np.mean(ndcgs)) if ndcgs else 0.0
	metrics["queries_evaluated"] = len(scores)
	return metrics


def main():
	parser = argparse.ArgumentParser(description="Evaluación de embeddings Jina v2")
	parser.add_argument("--model", required=True, help="ID de Hugging Face o ruta local del modelo")
	parser.add_argument("--data", required=True, help="CSV con consultas, documentos y relevancia")
	parser.add_argument("--query-col", default="query")
	parser.add_argument("--document-col", default="document")
	parser.add_argument("--relevance-col", default="relevance")
	parser.add_argument("--ks", nargs="+", type=int, default=[1, 3, 5, 10])
	parser.add_argument("--batch-size", type=int, default=32)
	parser.add_argument("--device", default=None, help="Por ejemplo: cpu, cuda o mps")
	args = parser.parse_args()

	if any(k <= 0 for k in args.ks) or args.batch_size <= 0:
		parser.error("--ks y --batch-size deben ser valores positivos")

	try:
		groups = load_pairs(args.data, args.query_col, args.document_col, args.relevance_col)
		model = SentenceTransformer(
			args.model, device=args.device, trust_remote_code=True
		)
		results = evaluate(model, groups, args.batch_size, sorted(set(args.ks)))
		print(json.dumps(results, ensure_ascii=False, indent=2))
	except Exception as exc:
		print(f"Error durante la evaluación: {exc}", file=sys.stderr)
		return 1
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
