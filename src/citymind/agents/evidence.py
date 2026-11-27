"""Build validated environmental evidence for advisory LLM analysis."""

import math

from citymind.ingestion.data_quality import MAX_DATA_AGE_HOURS

from citymind.detection.anomaly import (
    detect_pm25_anomaly,
    validate_quality_result,
)
from citymind.agents.mcp_investigation import (
    parse_measurement_timestamp,
)


def build_investigation_evidence(state: dict) -> dict:
    """Extract allowlisted evidence from investigation state."""

    if not isinstance(state, dict):
        raise ValueError("Invalid investigation state")

    analysis = state.get("analysis")
    quality = state.get("quality_result")

    if not isinstance(analysis, dict):
        raise ValueError("Missing investigation analysis")

    validated = validate_quality_result(quality)

    value = analysis.get("value")
    age = quality.get("age_hours")

    for number in (value, age):
        if type(number) not in (int, float):
            raise ValueError("Invalid evidence number")
        try:
            finite = math.isfinite(number)
        except OverflowError:
            finite = False
        if not finite:
            raise ValueError("Non-finite evidence number")

    measured_at = parse_measurement_timestamp(
        quality.get("measured_at")
    )

    measurement = state.get("measurement")

    if not isinstance(measurement, dict):
        raise ValueError("Missing original measurement")

    original_value = measurement.get("value")

    if (
        type(original_value) not in (int, float)
        or original_value != value
    ):
        raise ValueError("Measurement value mismatch")

    try:
        original_timestamp = parse_measurement_timestamp(
            measurement["period"]["datetimeTo"]["utc"]
        )
    except (KeyError, TypeError, ValueError):
        raise ValueError("Invalid original timestamp") from None

    if original_timestamp != measured_at:
        raise ValueError("Measurement timestamp mismatch")

    if validated["is_fresh"]:
        if not 0 <= age <= MAX_DATA_AGE_HOURS:
            raise ValueError("Inconsistent fresh measurement")
    elif 0 < age < MAX_DATA_AGE_HOURS:
        raise ValueError("Inconsistent stale measurement")

    expected = detect_pm25_anomaly(
        {"value": value},
        quality=quality,
    )

    for key in (
        "pollutant", "unit", "severity",
        "data_status", "is_anomaly",
        "eligible_for_live_alert",
    ):
        actual = analysis.get(key)
        if type(actual) is not type(expected[key]):
            raise ValueError("Invalid analysis field")
        if actual != expected[key]:
            raise ValueError("Inconsistent analysis evidence")

    return {
        "pollutant": expected["pollutant"],
        "value": float(value),
        "unit": expected["unit"],
        "measured_at": measured_at.isoformat(),
        "age_hours": float(age),
        "data_status": validated["data_status"],
        "is_fresh": validated["is_fresh"],
        "severity": expected["severity"],
        "is_anomaly": expected["is_anomaly"],
        "eligible_for_live_alert": expected[
            "eligible_for_live_alert"
        ],
    }
