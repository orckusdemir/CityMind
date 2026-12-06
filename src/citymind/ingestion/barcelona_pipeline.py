"""Offline Barcelona ingestion and quality assessment."""

from dataclasses import dataclass, asdict
from datetime import date
from typing import Literal

from citymind.ingestion.barcelona_json_parser import (
    parse_barcelona_json,
)

from citymind.ingestion.barcelona_normalizer import (
    BarcelonaNormalizedValue,
    normalize_barcelona_value,
)

from citymind.ingestion.barcelona_temporal import (
    BarcelonaTemporalAssessment,
    assess_barcelona_timestamp,
)


@dataclass(frozen=True, slots=True)
class BarcelonaAssessedMeasurement:

    normalized: BarcelonaNormalizedValue
    temporal: BarcelonaTemporalAssessment

    eligible_for_historical_analysis: Literal[False] = False
    eligible_for_live_alert: Literal[False] = False


@dataclass(frozen=True, slots=True)
class BarcelonaQualityReport:

    total: int

    valid: int
    missing: int
    invalid: int
    quarantined: int

    absent_hour_fields: int
    explicit_null_fields: int
    blank_measurements: int

    temporal_unverified: int
    temporal_invalid: int

    valid_ratio: float

    status: Literal[
        "empty",
        "unusable",
        "degraded",
        "clean",
    ]

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True, slots=True)
class BarcelonaIngestionResult:

    requested_date: date

    record_count: int
    station_count: int

    possible_truncation: bool

    measurements: tuple[
        BarcelonaAssessedMeasurement, ...
    ]

    quality: BarcelonaQualityReport

    @property
    def historical_candidates(self) -> tuple:
        return ()

    @property
    def live_alert_candidates(self) -> tuple:
        return ()

    @property
    def normalized_observations(self) -> tuple:
        return ()


def process_barcelona_payload(
    payload: bytes,
    requested_date: date,
) -> BarcelonaIngestionResult:
    """Process bounded JSON without network or persistence."""

    parsed = parse_barcelona_json(
        payload,
        requested_date,
    )

    assessed = tuple(
        BarcelonaAssessedMeasurement(
            normalized=normalize_barcelona_value(item),
            temporal=assess_barcelona_timestamp(item),
        )
        for item in parsed.measurements
    )

    numeric_counts = {
        "valid": 0,
        "missing": 0,
        "invalid": 0,
        "quarantined": 0,
    }

    temporal_counts = {
        "unverified": 0,
        "invalid": 0,
    }

    missing_counts = {
        "hour_field_absent": 0,
        "explicit_null": 0,
        "blank_measurement": 0,
    }

    for item in assessed:

        normalized = item.normalized

        numeric_counts[
            normalized.quality_status
        ] += 1

        temporal_counts[
            item.temporal.status
        ] += 1

        if normalized.quality_status == "missing":

            missing_counts[
                normalized.reason
            ] += 1

    total = len(assessed)

    if total != parsed.record_count * 24:
        raise RuntimeError(
            "Hourly expansion accounting mismatch"
        )

    if sum(numeric_counts.values()) != total:
        raise RuntimeError(
            "Numeric accounting mismatch"
        )

    if sum(temporal_counts.values()) != total:
        raise RuntimeError(
            "Temporal accounting mismatch"
        )

    if (
        sum(missing_counts.values())
        != numeric_counts["missing"]
    ):
        raise RuntimeError(
            "Missing field accounting mismatch"
        )

    valid = numeric_counts["valid"]

    valid_ratio = (
        round(valid / total, 6)
        if total
        else 0.0
    )

    if total == 0:
        status = "empty"

    elif valid == 0:
        status = "unusable"

    elif valid == total:
        status = "clean"

    else:
        status = "degraded"

    quality = BarcelonaQualityReport(
        total=total,
        valid=valid,
        missing=numeric_counts["missing"],
        invalid=numeric_counts["invalid"],
        quarantined=numeric_counts["quarantined"],
        absent_hour_fields=missing_counts[
            "hour_field_absent"
        ],
        explicit_null_fields=missing_counts[
            "explicit_null"
        ],
        blank_measurements=missing_counts[
            "blank_measurement"
        ],
        temporal_unverified=temporal_counts[
            "unverified"
        ],
        temporal_invalid=temporal_counts[
            "invalid"
        ],
        valid_ratio=valid_ratio,
        status=status,
    )

    return BarcelonaIngestionResult(
        requested_date=parsed.requested_date,
        record_count=parsed.record_count,
        station_count=parsed.station_count,
        possible_truncation=parsed.possible_truncation,
        measurements=assessed,
        quality=quality,
    )
