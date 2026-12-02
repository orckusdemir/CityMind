"""Local-cache investigation and persistence service."""

from citymind.api.services.measurements import list_measurements

from citymind.ingestion.data_quality import (
    check_measurement_freshness,
)

from citymind.detection.anomaly import detect_pm25_anomaly

from citymind.investigation.controller import (
    run_bounded_investigation,
)

from citymind.investigation.records import (
    EvidenceSnapshot,
    InvestigationRecord,
)

from citymind.investigation.repository import (
    save_investigation,
)


def snapshot_evidence(item):

    payload = item["payload"]

    fields = {}

    if (
        item["source"] == "Open-Meteo"
        and item["kind"] == "modeled_weather"
    ):
        fields = {
            "temperature_c": payload["temperature_c"],
            "humidity_percent": payload["humidity_percent"],
            "wind_speed_kmh": payload["wind_speed_kmh"],
        }

    elif (
        item["source"] == "OpenAQ"
        and item["kind"] == "historical_measurements"
    ):
        fields = {
            "pm25_value": payload["value"],
        }

    return EvidenceSnapshot(
        evidence_id=item["evidence_id"],
        source=item["source"],
        kind=item["kind"],
        observed_at=item["observed_at"],
        **fields,
    )


def investigate_latest_measurement():

    records = list_measurements(limit=1)

    if not records:
        return None

    measurement = records[0]

    core_measurement = measurement.to_core_measurement()

    quality = check_measurement_freshness(
        core_measurement
    )

    analysis = detect_pm25_anomaly(
        core_measurement,
        quality=quality,
    )

    state = {
        "measurement": core_measurement,
        "quality_result": quality,
        "analysis": analysis,
    }

    result = run_bounded_investigation(state)

    status = result["investigation_status"]

    if status not in ("sufficient", "not_required"):
        decision = "insufficient_evidence"

    elif analysis["data_status"] != "fresh":
        decision = "historical_analysis_only"

    elif analysis["severity"] in ("high", "review"):
        decision = "requires_human_review"

    else:
        decision = "no_action_required"

    record = InvestigationRecord(
        measurement_origin="trusted_local_cache",
        measurement_value=measurement.value,
        measured_at=measurement.measured_at,
        status=status,
        rounds=result["investigation_round"],
        decision=decision,
        severity=analysis["severity"],
        data_status=analysis["data_status"],
        stop_reason=result["investigation_stop_reason"],
        attempted_sources=tuple(
            result["investigation_attempted_sources"]
        ),
        remaining_gaps=tuple(
            result["investigation_gaps"]
        ),
        evidence=tuple(
            snapshot_evidence(item)
            for item in result["investigation_evidence"]
        ),
    )

    save_investigation(record)

    return record


if __name__ == "__main__":

    record = investigate_latest_measurement()

    if record is None:
        print("No local measurement available.")

    else:
        print(record.model_dump_json(indent=2))
