"""Conservative temporal validation for Vienna CSV data."""

import re

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from citymind.ingestion.vienna_csv_parser import (
    ViennaRawMeasurement,
)

TIMESTAMP_PATTERN = re.compile(
    r"[0-9]{2}\.[0-9]{2}\.[0-9]{4}, "
    r"[0-9]{2}:[0-9]{2}",
    flags=re.ASCII,
)

MISSING_TIMESTAMP_MARKERS = frozenset({
    "",
    "NE",
    "---",
})

TemporalStatus = Literal[
    "missing",
    "invalid",
    "unverified",
]

class ViennaTemporalError(ValueError):
    """Sanitized temporal validation error."""

@dataclass(frozen=True, slots=True)
class ViennaTemporalAssessment:

    raw_timestamp: str
    source_timezone: str

    local_timestamp: datetime | None
    measured_at: None

    status: TemporalStatus
    reason: str

    eligible_for_historical_analysis: Literal[False] = False
    eligible_for_live_alert: Literal[False] = False

def assess_vienna_timestamp(
    measurement: ViennaRawMeasurement,
) -> ViennaTemporalAssessment:
    """Validate local timestamp without assuming a UTC offset."""

    if type(measurement) is not ViennaRawMeasurement:
        raise ViennaTemporalError(
            "Expected Vienna raw measurement"
        )

    raw = measurement.raw_timestamp
    zone = measurement.source_timezone

    if type(raw) is not str or type(zone) is not str:
        raise ViennaTemporalError(
            "Invalid temporal field type"
        )

    if len(raw) > 256 or len(zone) > 16:
        raise ViennaTemporalError(
            "Temporal field limit exceeded"
        )

    def result(
        status: TemporalStatus,
        reason: str,
        local: datetime | None = None,
    ) -> ViennaTemporalAssessment:

        return ViennaTemporalAssessment(
            raw_timestamp=raw,
            source_timezone=zone,
            local_timestamp=local,
            measured_at=None,
            status=status,
            reason=reason,
        )

    if zone != "MESZ":
        return result(
            "invalid",
            "unsupported_timezone_label",
        )

    if raw in MISSING_TIMESTAMP_MARKERS:
        return result(
            "missing",
            "source_timestamp_missing",
        )

    if not TIMESTAMP_PATTERN.fullmatch(raw):
        return result(
            "invalid",
            "invalid_timestamp_format",
        )

    try:
        local = datetime.strptime(
            raw,
            "%d.%m.%Y, %H:%M",
        )
    except ValueError:
        return result(
            "invalid",
            "invalid_calendar_timestamp",
        )

    return result(
        "unverified",
        "source_timezone_semantics_unverified",
        local,
    )
