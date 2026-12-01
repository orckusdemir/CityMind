"""Canonical semantic incident document representation."""


def build_incident_document(incident: dict) -> str:
    """Serialize an incident using the canonical format."""
    return (
        f"Historical PM2.5 measurement: "
        f"{incident['measurement_value']} µg/m³. "
        f"Measured at: {incident['measured_at']}. "
        f"Data status at analysis: {incident['data_status']}. "
        f"Severity: {incident['severity']}. "
        f"Decision: {incident['decision']}."
    )
