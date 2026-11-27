"""Build controlled environmental semantic search queries."""

from citymind.agents.evidence import build_investigation_evidence


def build_semantic_query(state: dict) -> str:
    """Generate a query from validated environmental evidence."""

    evidence = build_investigation_evidence(state)

    return (
        "PM2.5 particulate matter air pollution. "
        f"Measurement: {evidence['value']} µg/m³. "
        f"Severity: {evidence['severity']}. "
        f"Data status: {evidence['data_status']}. "
        "Environmental knowledge, historical incidents, "
        "data quality and safe interpretation."
    )
