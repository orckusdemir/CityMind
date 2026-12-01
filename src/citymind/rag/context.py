"""Build bounded, source-attributed RAG context."""

import json
from pathlib import Path

from citymind.memory.incident_integrity import verify_incident_integrity

from citymind.knowledge.integrity import verify_knowledge_integrity
from citymind.memory.semantic_store import validate_retrieval_result

MAX_CONTEXT_CHARS = 6000
MAX_CONTEXT_DOCUMENTS = 5

def build_rag_context(
    results: list[dict],
    db_path: str | Path | None = None,
) -> str:
    """Serialize retrieved documents as untrusted context."""

    if not isinstance(results, list):
        raise ValueError("Invalid retrieval results")

    context = {
        "trust_level": "untrusted_advisory_context",
        "documents": [],
    }

    for result in results[:MAX_CONTEXT_DOCUMENTS]:
        validate_retrieval_result(result)

        metadata = result["metadata"]

        if metadata["source_type"] == "knowledge":
            if not verify_knowledge_integrity(result):
                continue

        if metadata["source_type"] == "incident":
            if db_path is None or not verify_incident_integrity(result, db_path):
                continue

        entry = {
            "document_id": result["vector_id"],
            "source_type": metadata["source_type"],
            "source_id": metadata["source_id"],
            "source_reference": metadata["source_reference"],
            "historical": metadata["source_type"] == "incident",
            "content": result["document"],
            "distance": result["distance"],
        }

        context["documents"].append(entry)

        if len(json.dumps(context, ensure_ascii=False)) > MAX_CONTEXT_CHARS:
            context["documents"].pop()
            break

    return json.dumps(context, ensure_ascii=False)
