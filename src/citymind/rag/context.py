"""Build bounded, source-attributed RAG context."""

import json

from citymind.memory.semantic_store import validate_retrieval_result

MAX_CONTEXT_CHARS = 6000
MAX_CONTEXT_DOCUMENTS = 5

def build_rag_context(results: list[dict]) -> str:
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
