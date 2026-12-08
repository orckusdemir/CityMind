"""CITYMIND environmental knowledge indexing."""

from pathlib import Path

from citymind.embeddings.provider import EmbeddingProvider
from citymind.knowledge import dataset
from citymind.memory.semantic_store import save_semantic_document


def index_knowledge_base(
    provider: EmbeddingProvider,
    persist_directory: str | Path = "chroma",
) -> list[str]:
    """Seed or refresh curated documents by stable ID."""

    documents = dataset.KNOWLEDGE_DOCUMENTS
    ids = [doc.document_id for doc in documents]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate knowledge document IDs")

    indexed = []

    for doc in documents:
        vector_id = save_semantic_document(
            document_id=doc.document_id,
            document=doc.to_text(),
            provider=provider,
            persist_directory=persist_directory,
            source_type="knowledge",
            source_id=doc.document_id,
            source_reference=doc.source_reference,
            city_id=doc.city_id,
        )
        indexed.append(vector_id)

    return indexed
