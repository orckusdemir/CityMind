"""
CITYMIND persistent semantic vector memory.

Uses explicit local embeddings and isolates semantic
documents from deterministic numeric incident vectors.
"""

import warnings
from pathlib import Path

import chromadb

from citymind.embeddings.provider import EmbeddingProvider


COLLECTION_NAME = "citymind_semantic"
SCHEMA_VERSION = 1
DISTANCE_METRIC = "cosine"


class SemanticStoreError(Exception):
    """Base exception for semantic memory operations."""


class SemanticCompatibilityError(SemanticStoreError):
    """Raised when collection configuration is incompatible."""


def build_collection_metadata(
    provider: EmbeddingProvider,
) -> dict[str, str | int]:
    """Build versioned semantic collection metadata."""

    model_id = provider.model_id
    dimension = provider.dimension

    if not isinstance(model_id, str) or not model_id.strip():
        raise SemanticCompatibilityError(
            "Invalid embedding model identity"
        )

    if type(dimension) is not int or dimension <= 0:
        raise SemanticCompatibilityError(
            "Invalid embedding dimension"
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "embedding_model_id": model_id,
        "embedding_dimension": dimension,
    }


def validate_collection_compatibility(
    collection,
    provider: EmbeddingProvider,
) -> None:
    """Reject incompatible semantic collections."""

    expected = build_collection_metadata(provider)
    metadata = collection.metadata

    if not isinstance(metadata, dict):
        raise SemanticCompatibilityError(
            "Missing semantic collection metadata"
        )

    for key, value in expected.items():
        actual = metadata.get(key)

        if type(actual) is not type(value) or actual != value:
            raise SemanticCompatibilityError(
                f"Incompatible collection metadata: {key}"
            )

    # ChromaDB 1.5.9 compatibility:
    # Explicit embeddings may use a legacy configuration marker.
    # Preserve strict validation and all unrelated warnings.
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message=r"^legacy embedding function config$",
            category=DeprecationWarning,
            module=r"^chromadb\.api\.models\.CollectionCommon$",
        )

        configuration = collection.configuration
    hnsw = configuration.get("hnsw")

    if not isinstance(hnsw, dict) or hnsw.get(
        "space"
    ) != DISTANCE_METRIC:
        raise SemanticCompatibilityError(
            "Incompatible collection distance metric"
        )

    if (
        "embedding_function" not in configuration
        or configuration["embedding_function"] is not None
    ):
        raise SemanticCompatibilityError(
            "Unexpected automatic embedding function"
        )


def get_semantic_collection(
    provider: EmbeddingProvider,
    persist_directory: str | Path = "chroma",
):
    """Open or create a compatible semantic collection."""

    metadata = build_collection_metadata(provider)

    try:
        client = chromadb.PersistentClient(
            path=str(persist_directory),
        )

        collection = client.get_or_create_collection(
            name=COLLECTION_NAME,
            configuration={
                "hnsw": {"space": DISTANCE_METRIC},
            },
            metadata=metadata,
            embedding_function=None,
        )

        validate_collection_compatibility(
            collection,
            provider,
        )

        return collection

    except SemanticStoreError:
        raise

    except Exception:
        raise SemanticStoreError(
            "Unable to initialize semantic collection"
        ) from None


def validate_semantic_embedding(
    embedding: list[float],
    dimension: int,
) -> None:
    """Validate semantic vectors before storage or retrieval."""
    import math

    if type(dimension) is not int or dimension <= 0:
        raise SemanticCompatibilityError(
            "Invalid embedding dimension"
        )

    if not isinstance(embedding, list) or len(embedding) != dimension:
        raise SemanticCompatibilityError(
            "Unexpected semantic embedding shape"
        )

    if any(
        type(value) is not float or not math.isfinite(value)
        for value in embedding
    ):
        raise SemanticCompatibilityError(
            "Invalid semantic embedding values"
        )

    norm = math.hypot(*embedding)

    if not math.isclose(norm, 1.0, rel_tol=1e-5):
        raise SemanticCompatibilityError(
            "Semantic embedding must be normalized"
        )


def save_semantic_document(
    document_id: str,
    document: str,
    provider: EmbeddingProvider,
    persist_directory: str | Path = "chroma",
    *,
    source_type: str,
    source_id: str,
    source_reference: str,
) -> str:
    """Index a document using explicit local embeddings."""

    if (
        not isinstance(document_id, str)
        or not document_id.strip()
        or len(document_id) > 256
    ):
        raise ValueError("Invalid semantic document ID")

    if not isinstance(document, str) or not document.strip():
        raise ValueError("Invalid semantic document")

    metadata = build_document_metadata(
        source_type, source_id, source_reference
    )

    collection = get_semantic_collection(
        provider, persist_directory
    )

    embedding = provider.embed_document(document)

    validate_semantic_embedding(
        embedding, provider.dimension
    )

    try:
        collection.upsert(
            ids=[document_id],
            documents=[document],
            embeddings=[embedding],
            metadatas=[metadata],
        )
    except Exception:
        raise SemanticStoreError(
            "Unable to index semantic document"
        ) from None

    return document_id


def build_document_metadata(
    source_type: str,
    source_id: str,
    source_reference: str,
) -> dict[str, str]:
    """Build provenance metadata for semantic documents."""

    if source_type not in ("incident", "knowledge"):
        raise ValueError("Invalid semantic source type")

    metadata = {
        "source_type": source_type,
        "source_id": source_id,
        "source_reference": source_reference,
    }

    for value in metadata.values():
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > 2048
        ):
            raise ValueError("Invalid semantic source metadata")

    return metadata


def search_semantic_documents(
    query: str,
    provider: EmbeddingProvider,
    persist_directory: str | Path = "chroma",
    limit: int = 5,
) -> list[dict]:
    """Retrieve semantically similar documents."""

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Invalid semantic query")

    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Invalid semantic search limit")

    collection = get_semantic_collection(
        provider, persist_directory
    )

    count = collection.count()

    if count == 0:
        return []

    embedding = provider.embed_query(query)

    validate_semantic_embedding(
        embedding, provider.dimension
    )

    try:
        results = collection.query(
            query_embeddings=[embedding],
            n_results=min(limit, count),
            include=["documents", "metadatas", "distances"],
        )
    except Exception:
        raise SemanticStoreError(
            "Unable to search semantic documents"
        ) from None

    documents = [
        {
            "vector_id": vector_id,
            "document": document,
            "metadata": metadata,
            "distance": float(distance),
        }
        for vector_id, document, metadata, distance in zip(
            results["ids"][0],
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
            strict=True,
        )
    ]

    for result in documents:
        validate_retrieval_result(result)

    return documents


def validate_retrieval_result(result: dict) -> None:
    """Validate retrieved semantic documents."""
    import math

    if not isinstance(result, dict):
        raise SemanticStoreError("Invalid retrieval result")

    for key in ("vector_id", "document"):
        value = result.get(key)
        if not isinstance(value, str) or not value.strip():
            raise SemanticStoreError(
                "Invalid retrieved document"
            )

    metadata = result.get("metadata")

    if not isinstance(metadata, dict):
        raise SemanticStoreError(
            "Missing retrieval metadata"
        )

    try:
        build_document_metadata(
            metadata.get("source_type"),
            metadata.get("source_id"),
            metadata.get("source_reference"),
        )
    except ValueError:
        raise SemanticStoreError(
            "Invalid retrieval metadata"
        ) from None

    distance = result.get("distance")

    if (
        type(distance) is not float
        or not math.isfinite(distance)
        or not -1e-6 <= distance <= 2.000001
    ):
        raise SemanticStoreError(
            "Invalid cosine distance"
        )
