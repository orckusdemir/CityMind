"""Verify retrieved incident documents against SQLite."""

import math
from pathlib import Path

from citymind.ingestion.data_quality import parse_utc_datetime

from citymind.memory.database import get_incident
from citymind.memory.incident_document import build_incident_document


def verify_incident_integrity(
    result: dict,
    db_path: str | Path,
) -> bool:
    """Reject missing or modified incident documents."""
    metadata = result["metadata"]

    if metadata["source_type"] != "incident":
        return False

    source_id = metadata["source_id"]

    if not source_id.isascii() or not source_id.isdecimal():
        return False

    if len(source_id) > 19:
        return False

    incident_id = int(source_id)

    if not 1 <= incident_id <= 2**63 - 1:
        return False

    if source_id != str(incident_id):
        return False

    if result["vector_id"] != f"incident-{incident_id}":
        return False

    if metadata["source_reference"] != f"sqlite:incidents:{incident_id}":
        return False

    incident = get_incident(incident_id, db_path=db_path)

    if incident is None:
        return False

    value = incident["measurement_value"]
    if type(value) not in (int, float):
        return False

    if not math.isfinite(value) or value < 0:
        return False

    if incident["data_status"] not in ("fresh", "stale"):
        return False

    if incident["severity"] not in ("normal", "review", "high"):
        return False

    if incident["decision"] not in (
        "historical_analysis_only",
        "no_action_required",
        "monitor_closely",
        "requires_investigation",
    ):
        return False

    try:
        parse_utc_datetime(incident["measured_at"])
    except (ValueError, TypeError, AttributeError, OverflowError):
        return False

    return result["document"] == build_incident_document(incident)
