"""Deterministic integrity checks for curated knowledge."""

from citymind.knowledge.dataset import KNOWLEDGE_DOCUMENTS


def verify_knowledge_integrity(result: dict) -> bool:
    """Match a validated retrieval result to curated knowledge."""
    metadata = result["metadata"]

    if metadata["source_type"] != "knowledge":
        return False

    return any(
        result["vector_id"] == doc.document_id
        and metadata["source_id"] == doc.document_id
        and metadata["source_reference"] == doc.source_reference
        and result["document"] == doc.to_text()
        for doc in KNOWLEDGE_DOCUMENTS
    )
