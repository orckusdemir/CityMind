"""Temporary Chroma coverage for retrieval eligibility and corpus lifecycle."""

import json

import pytest

from citymind.knowledge import dataset
from citymind.knowledge.indexer import index_knowledge_base
from citymind.knowledge.models import KnowledgeDocument
from citymind.memory.semantic_store import (
    SemanticStoreError,
    get_semantic_collection,
    save_semantic_document,
)
from citymind.rag.city_context import retrieve_city_knowledge
from citymind.rag.context import MAX_CONTEXT_DOCUMENTS, build_rag_context
from citymind.rag.retriever import MAX_RETRIEVAL_CANDIDATES, retrieve_rag_context
from test_rag_context import StubEmbeddingProvider


class RankedFixtureEmbeddings(StubEmbeddingProvider):
    def embed_document(self, text):
        if text.startswith("Ranked first"):
            return super().embed_document(text)
        return [0.0, 1.0] + [0.0] * 382


def write_unrelated(directory, provider, count, source_type):
    collection = get_semantic_collection(provider, directory)
    text = "Ranked first irrespective of admissibility"
    ids = [f"unrelated-{source_type}-{index:02}" for index in range(count)]
    collection.upsert(
        ids=ids,
        embeddings=[provider.embed_document(text)] * count,
        documents=[text] * count,
        metadatas=[
            {"source_type": source_type, "source_id": key, "source_reference": f"fixture:{key}"}
            for key in ids
        ],
    )


def test_native_city_and_source_filters_precede_neighbor_limit(tmp_path, monkeypatch):
    provider = RankedFixtureEmbeddings()
    local = KnowledgeDocument("fixture-vienna", "Local", "Technical note", "fixture:a", "vienna")
    foreign = tuple(
        KnowledgeDocument(f"fixture-bcn-{n:02}", "Ranked first", "Other city", "fixture:b", "barcelona")
        for n in range(MAX_RETRIEVAL_CANDIDATES + 1)
    )
    global_note = dataset.KNOWLEDGE_DOCUMENTS[0]
    monkeypatch.setattr(dataset, "KNOWLEDGE_DOCUMENTS", (*foreign, local, global_note))
    index_knowledge_base(provider, tmp_path)
    write_unrelated(tmp_path, provider, MAX_RETRIEVAL_CANDIDATES + 1, "incident")
    write_unrelated(tmp_path, provider, MAX_RETRIEVAL_CANDIDATES + 1, "knowledge")

    context = json.loads(retrieve_city_knowledge("vienna", provider, tmp_path))
    documents = context["documents"]
    assert [doc["document_id"] for doc in documents] == [local.document_id, global_note.document_id]
    assert documents[0]["city_id"] == "vienna"
    assert documents[0]["source_type"] == "knowledge"
    assert documents[0]["source_id"] == local.document_id
    assert documents[0]["source_reference"] == "fixture:a"
    assert documents[0]["distance"] > 0
    assert "city_id" not in documents[1]

    # Legacy global records continue to work. A conflicting scope on a canonical ID
    # fails integrity even when its ID and source type passed native filters.
    save_semantic_document(
        local.document_id, local.to_text(), provider, tmp_path,
        source_type="knowledge", source_id=local.document_id,
        source_reference=local.source_reference, city_id="barcelona",
    )
    context = json.loads(retrieve_city_knowledge("vienna", provider, tmp_path))
    assert [doc["document_id"] for doc in context["documents"]] == [global_note.document_id]


def test_bounded_overfetch_refills_after_invalid_mixed_corpus_candidates(tmp_path, monkeypatch):
    provider = RankedFixtureEmbeddings()
    corpus = tmp_path / "vector"
    document = dataset.KNOWLEDGE_DOCUMENTS[0]
    monkeypatch.setattr(dataset, "KNOWLEDGE_DOCUMENTS", (document,))
    index_knowledge_base(provider, corpus)
    write_unrelated(corpus, provider, 8, "incident")

    # Mixed retrieval supports canonical incident records from the supplied DB.
    # These higher-ranked fixture rows have no canonical SQLite source.
    context = json.loads(retrieve_rag_context(
        "PM2.5", provider, corpus, db_path=tmp_path / "empty.db",
    ))
    assert [entry["document_id"] for entry in context["documents"]] == [document.document_id]

    write_unrelated(corpus, provider, MAX_RETRIEVAL_CANDIDATES + 1, "incident")
    context = json.loads(retrieve_rag_context(
        "PM2.5", provider, corpus, db_path=tmp_path / "empty.db",
    ))
    assert context["documents"] == []


def test_seeding_is_idempotent_and_rank_ties_are_stable(tmp_path):
    provider = StubEmbeddingProvider()
    ids = index_knowledge_base(provider, tmp_path)
    assert index_knowledge_base(provider, tmp_path) == ids
    assert get_semantic_collection(provider, tmp_path).count() == len(ids)

    first = retrieve_city_knowledge("izmir", provider, tmp_path)
    assert first == retrieve_city_knowledge("izmir", provider, tmp_path)
    documents = json.loads(first)["documents"]
    assert [doc["document_id"] for doc in documents] == sorted(ids)[:MAX_CONTEXT_DOCUMENTS]


def test_duplicate_candidates_do_not_consume_context_slots():
    def hit(doc):
        return {
            "vector_id": doc.document_id,
            "document": doc.to_text(),
            "distance": 0.1,
            "metadata": {
                "source_type": "knowledge", "source_id": doc.document_id,
                "source_reference": doc.source_reference,
            },
        }

    first, second = map(hit, dataset.KNOWLEDGE_DOCUMENTS[:2])
    context = json.loads(build_rag_context([first] * MAX_CONTEXT_DOCUMENTS + [second]))
    assert [item["document_id"] for item in context["documents"]] == [
        first["vector_id"], second["vector_id"],
    ]


def test_empty_collection_skips_embedding_and_missing_store_is_not_created(tmp_path):
    class EmptyCorpusProvider(StubEmbeddingProvider):
        def embed_query(self, text):
            pytest.fail("Empty corpus must not call the embedding provider")

    provider = EmptyCorpusProvider()
    directory = tmp_path / "missing"
    assert json.loads(retrieve_city_knowledge("izmir", provider, directory))["documents"] == []
    assert not directory.exists()
    get_semantic_collection(provider, directory)
    assert json.loads(retrieve_city_knowledge("izmir", provider, directory))["documents"] == []


def test_incompatible_storage_surfaces_typed_failure(tmp_path):
    provider = StubEmbeddingProvider()
    index_knowledge_base(provider, tmp_path)
    incompatible = RankedFixtureEmbeddings()
    incompatible.model_id = "fixture-incompatible"
    with pytest.raises(SemanticStoreError, match="embedding_model_id"):
        retrieve_city_knowledge("izmir", incompatible, tmp_path)
