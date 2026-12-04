"""Semantic collection compatibility tests."""

from types import SimpleNamespace

import pytest

from citymind.memory.semantic_store import (
    SemanticCompatibilityError,
    get_semantic_collection,
)


@pytest.mark.filterwarnings(
    r"ignore:^legacy embedding function config$:DeprecationWarning:^chromadb\.api\.models\.CollectionCommon$"
)
def test_semantic_collection_lifecycle(tmp_path):
    provider = SimpleNamespace(
        model_id="test-model-v1", dimension=384
    )

    collection = get_semantic_collection(provider, tmp_path)

    assert collection.count() == 0
    assert collection.metadata["embedding_dimension"] == 384
    assert collection.configuration["hnsw"]["space"] == "cosine"
    assert collection.configuration["embedding_function"] is None

    reopened = get_semantic_collection(provider, tmp_path)
    assert reopened.id == collection.id

    incompatible = SimpleNamespace(
        model_id="test-model-v2", dimension=384
    )

    with pytest.raises(SemanticCompatibilityError):
        get_semantic_collection(incompatible, tmp_path)

    reopened = get_semantic_collection(provider, tmp_path)
    assert reopened.metadata["embedding_model_id"] == "test-model-v1"


def test_valid_semantic_embedding():
    from citymind.memory.semantic_store import (
        validate_semantic_embedding,
    )

    validate_semantic_embedding(
        [1.0] + [0.0] * 383, 384
    )


@pytest.mark.parametrize("embedding", [
    [1.0],
    [0.0] * 384,
    [2.0] + [0.0] * 383,
    [float("nan")] + [0.0] * 383,
    [float("inf")] + [0.0] * 383,
    [True] + [0.0] * 383,
    [1] + [0.0] * 383,
])
def test_invalid_semantic_embedding(embedding):
    from citymind.memory.semantic_store import (
        validate_semantic_embedding,
    )

    with pytest.raises(SemanticCompatibilityError):
        validate_semantic_embedding(embedding, 384)
