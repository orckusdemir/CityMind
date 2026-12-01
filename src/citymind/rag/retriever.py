"""CITYMIND semantic retrieval and context integration."""

from pathlib import Path

from citymind.embeddings.provider import EmbeddingProvider
from citymind.memory.semantic_store import search_semantic_documents
from citymind.rag.context import (
    MAX_CONTEXT_DOCUMENTS,
    build_rag_context,
)

def retrieve_rag_context(
    query: str,
    provider: EmbeddingProvider,
    persist_directory: str | Path = "chroma",
    db_path: str | Path | None = None,
) -> str:
    """Retrieve documents and build bounded advisory context."""

    results = search_semantic_documents(
        query=query,
        provider=provider,
        persist_directory=persist_directory,
        limit=MAX_CONTEXT_DOCUMENTS,
    )

    return build_rag_context(results, db_path=db_path)
