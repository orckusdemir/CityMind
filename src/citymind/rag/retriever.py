"""CITYMIND semantic retrieval and context integration."""

from pathlib import Path

from citymind.embeddings.provider import EmbeddingProvider
from citymind.memory.semantic_store import search_semantic_documents
from citymind.rag.context import (
    MAX_RETRIEVAL_CANDIDATES,
    build_rag_context,
)


def retrieve_rag_context(
    query: str,
    provider: EmbeddingProvider,
    persist_directory: str | Path = "chroma",
    db_path: str | Path | None = None,
    *,
    city_id: str | None = None,
) -> str:
    """Retrieve documents and build bounded advisory context."""

    from citymind.city_registry import get_city_config
    from citymind.knowledge import dataset

    if city_id is not None:
        get_city_config(city_id)
    knowledge_only = db_path is None or city_id is not None
    document_ids = None
    if knowledge_only:
        document_ids = [
            doc.document_id for doc in dataset.KNOWLEDGE_DOCUMENTS
            if doc.city_id is None or doc.city_id == city_id
        ]

    results = search_semantic_documents(
        query=query,
        provider=provider,
        persist_directory=persist_directory,
        limit=MAX_RETRIEVAL_CANDIDATES,
        where={"source_type": "knowledge"} if knowledge_only else {
            "source_type": {"$in": ["knowledge", "incident"]},
        },
        document_ids=document_ids,
        skip_invalid=True,
    )

    return build_rag_context(results, db_path=db_path, city_id=city_id)
