"""CITYMIND deterministic retrieval evaluation."""

import json
from tempfile import TemporaryDirectory

from citymind.evaluation.dataset import load_dataset
from citymind.knowledge.indexer import index_knowledge_base
from citymind.rag.retriever import retrieve_rag_context


def evaluate_retrieval(path, provider):
    data = load_dataset(path)
    results = []

    with TemporaryDirectory() as directory:
        index_knowledge_base(provider, directory)

        for case in data["cases"]:
            context = json.loads(retrieve_rag_context(
                case["query"], provider, directory
            ))
            retrieved = [
                doc["source_id"]
                for doc in context["documents"]
            ]
            expected = set(case["expected_document_ids"])

            ranks = [
                rank for rank, doc_id in enumerate(retrieved, 1)
                if doc_id in expected
            ]

            results.append({
                "id": case["id"],
                "expected_ids": sorted(expected),
                "retrieved_ids": retrieved,
                "recall_at_1": len(
                    expected.intersection(retrieved[:1])
                ) / len(expected),
                "recall_at_5": len(
                    expected.intersection(retrieved[:5])
                ) / len(expected),
                "reciprocal_rank": 1 / min(ranks) if ranks else 0.0,
            })

    return results
