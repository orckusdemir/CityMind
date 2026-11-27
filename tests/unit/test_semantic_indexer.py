"""Semantic incident indexing integration test."""

from citymind.memory.database import save_incident
from citymind.memory.semantic_indexer import index_semantic_incident
from citymind.memory.semantic_store import get_semantic_collection


class TestEmbeddingProvider:
    model_id = "test-semantic-model-v1"
    dimension = 384

    def embed_document(self, text):
        return [1.0] + [0.0] * 383


def test_semantic_incident_indexing(tmp_path):
    db_path = tmp_path / "incidents.db"
    chroma_path = tmp_path / "semantic"
    provider = TestEmbeddingProvider()

    incident_id = save_incident(
        measurement_value=42.0,
        measured_at="2022-01-01T12:00:00Z",
        data_status="stale",
        severity="high",
        decision="historical_analysis_only",
        db_path=db_path,
    )

    result = index_semantic_incident(
        incident_id, provider, db_path, chroma_path
    )

    assert result["index_status"] == "indexed"
    assert result["vector_id"] == f"incident-{incident_id}"

    collection = get_semantic_collection(provider, chroma_path)
    record = collection.get(ids=[result["vector_id"]])

    assert collection.count() == 1
    assert "42.0" in record["documents"][0]
    assert "2022-01-01T12:00:00Z" in record["documents"][0]
    assert "stale" in record["documents"][0]
    assert record["metadatas"][0] == {
        "source_type": "incident",
        "source_id": str(incident_id),
        "source_reference": f"sqlite:incidents:{incident_id}",
    }
