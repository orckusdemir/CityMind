"""CITYMIND semantic incident indexing."""

from pathlib import Path

from citymind.embeddings.provider import EmbeddingProvider
from citymind.memory.database import get_incident
from citymind.memory.semantic_store import save_semantic_document


def index_semantic_incident(
    incident_id: int,
    provider: EmbeddingProvider,
    db_path: str | Path,
    persist_directory: str | Path,
) -> dict:
    """Index an existing incident as a semantic document."""

    incident = get_incident(incident_id, db_path=db_path)

    if incident is None:
        return {
            "index_status": "not_found",
            "vector_id": None,
        }

    document = (
        f"Historical PM2.5 measurement: "
        f"{incident['measurement_value']} µg/m³. "
        f"Measured at: {incident['measured_at']}. "
        f"Data status at analysis: {incident['data_status']}. "
        f"Severity: {incident['severity']}. "
        f"Decision: {incident['decision']}."
    )

    vector_id = save_semantic_document(
        document_id=f"incident-{incident_id}",
        document=document,
        provider=provider,
        persist_directory=persist_directory,
        source_type="incident",
        source_id=str(incident_id),
        source_reference=f"sqlite:incidents:{incident_id}",
    )

    return {
        "index_status": "indexed",
        "vector_id": vector_id,
    }
