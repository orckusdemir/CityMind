"""Conservative Barcelona hourly temporal validation."""

from dataclasses import dataclass
from datetime import date
from typing import Literal

from citymind.ingestion.barcelona_json_parser import (
    BarcelonaRawMeasurement,
)


class BarcelonaTemporalError(ValueError):
    """Sanitized Barcelona temporal validation error."""


TemporalStatus = Literal[
    "unverified",
    "invalid",
]


@dataclass(frozen=True, slots=True)
class BarcelonaTemporalAssessment:

    source_date: date

    source_date_text: str
    hour_field: str
    hour_index: int

    measured_at: None

    status: TemporalStatus
    reason: str

    eligible_for_historical_analysis: Literal[False] = False
    eligible_for_live_alert: Literal[False] = False


def assess_barcelona_timestamp(
    measurement: BarcelonaRawMeasurement,
) -> BarcelonaTemporalAssessment:
    """Validate hourly coordinates without inferring UTC time."""

    if type(measurement) is not BarcelonaRawMeasurement:
        raise BarcelonaTemporalError(
            "Expected Barcelona raw measurement"
        )

    if type(measurement.source_date) is not date:
        raise BarcelonaTemporalError(
            "Invalid source date type"
        )

    if type(measurement.source_date_text) is not str:
        raise BarcelonaTemporalError(
            "Invalid source date text type"
        )

    if type(measurement.hour_field) is not str:
        raise BarcelonaTemporalError(
            "Invalid hour field type"
        )

    if type(measurement.hour_index) is not int:
        raise BarcelonaTemporalError(
            "Invalid hour index type"
        )

    if (
        len(measurement.source_date_text) > 256
        or len(measurement.hour_field) > 16
    ):
        raise BarcelonaTemporalError(
            "Temporal field limit exceeded"
        )

    def result(
        status: TemporalStatus,
        reason: str,
    ) -> BarcelonaTemporalAssessment:

        return BarcelonaTemporalAssessment(
            source_date=measurement.source_date,
            source_date_text=measurement.source_date_text,
            hour_field=measurement.hour_field,
            hour_index=measurement.hour_index,
            measured_at=None,
            status=status,
            reason=reason,
        )

    expected_date_text = (
        measurement.source_date.isoformat()
        + "T00:00:00.000"
    )

    if measurement.source_date_text != expected_date_text:

        return result(
            "invalid",
            "source_date_mismatch",
        )

    if not 1 <= measurement.hour_index <= 24:

        return result(
            "invalid",
            "hour_index_out_of_range",
        )

    expected_hour_field = (
        f"h{measurement.hour_index:02d}"
    )

    if measurement.hour_field != expected_hour_field:

        return result(
            "invalid",
            "hour_field_mismatch",
        )

    return result(
        "unverified",
        "source_hour_and_timezone_semantics_unverified",
    )
