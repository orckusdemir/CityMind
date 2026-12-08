"""Deterministic integrity checks for curated knowledge."""

from citymind.knowledge import dataset


def verify_knowledge_integrity(result: dict, *, city_id: str | None = None) -> bool:
    """Match a validated retrieval result to curated knowledge."""
    metadata = result["metadata"]

    if metadata["source_type"] != "knowledge":
        return False

    return any(
        result["vector_id"] == doc.document_id
        and metadata["source_id"] == doc.document_id
        and metadata["source_reference"] == doc.source_reference
        and metadata.get("city_id") == doc.city_id
        and (doc.city_id is None or doc.city_id == city_id)
        and result["document"] == doc.to_text()
        for doc in dataset.KNOWLEDGE_DOCUMENTS
    )
