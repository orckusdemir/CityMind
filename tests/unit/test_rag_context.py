"""Focused RAG context integration tests."""

import json

from citymind.memory.semantic_store import save_semantic_document
from citymind.rag.context import build_rag_context, MAX_CONTEXT_CHARS
from citymind.rag.retriever import retrieve_rag_context


class StubEmbeddingProvider:
    model_id = "test-rag-model-v1"
    dimension = 384

    def embed_document(self, text):
        return [1.0] + [0.0] * 383

    def embed_query(self, text):
        return [1.0] + [0.0] * 383


def test_rag_retrieval(tmp_path):
    provider = StubEmbeddingProvider()

    save_semantic_document(
        "incident-1", "Historical PM2.5 measurement.",
        provider, tmp_path,
        source_type="incident",
        source_id="1",
        source_reference="sqlite:incidents:1",
    )

    raw = retrieve_rag_context(
        "PM2.5", provider, tmp_path
    )
    context = json.loads(raw)
    doc = context["documents"][0]

    assert context["trust_level"] == "untrusted_advisory_context"
    assert doc["historical"] is True
    assert doc["source_reference"] == "sqlite:incidents:1"
    assert doc["document_id"] == "incident-1"
    assert len(raw) <= MAX_CONTEXT_CHARS


def test_empty_rag_context():
    assert json.loads(build_rag_context([]))["documents"] == []


def test_rag_context_size_limit():
    result = {
        "vector_id": "knowledge-test",
        "document": "x" * 7000,
        "metadata": {
            "source_type": "knowledge",
            "source_id": "test",
            "source_reference": "test:source",
        },
        "distance": 0.1,
    }

    raw = build_rag_context([result])
    assert len(raw) <= MAX_CONTEXT_CHARS
    assert json.loads(raw)["documents"] == []
