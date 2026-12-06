"""Offline Vienna ingestion and conservative quality assessment."""

from dataclasses import dataclass
from typing import Literal

from citymind.ingestion.vienna_csv_parser import (
    parse_vienna_csv,
)

from citymind.ingestion.vienna_normalizer import (
    ViennaNormalizedValue,
    normalize_vienna_value,
)

from citymind.ingestion.vienna_temporal import (
    ViennaTemporalAssessment,
    assess_vienna_timestamp,
)

@dataclass(frozen=True, slots=True)
class ViennaAssessedMeasurement:

    normalized: ViennaNormalizedValue
    temporal: ViennaTemporalAssessment

    eligible_for_historical_analysis: Literal[False] = False
    eligible_for_live_alert: Literal[False] = False

@dataclass(frozen=True, slots=True)
class ViennaQualityReport:

    total: int

    valid: int
    missing: int
    invalid: int
    quarantined: int

    temporal_unverified: int
    temporal_missing: int
    temporal_invalid: int

    valid_ratio: float

    status: Literal[
        "empty",
        "unusable",
        "degraded",
        "clean",
    ]

    def to_dict(self):

        return {
            "total": self.total,
            "valid": self.valid,
            "missing": self.missing,
            "invalid": self.invalid,
            "quarantined": self.quarantined,
            "temporal_unverified": self.temporal_unverified,
            "temporal_missing": self.temporal_missing,
            "temporal_invalid": self.temporal_invalid,
            "valid_ratio": self.valid_ratio,
            "status": self.status,
        }

@dataclass(frozen=True, slots=True)
class ViennaIngestionResult:

    format_version: str
    raw_file_timestamp: str
    station_count: int

    measurements: tuple[ViennaAssessedMeasurement, ...]
    quality: ViennaQualityReport

    @property
    def historical_candidates(self) -> tuple:
        return ()

    @property
    def live_alert_candidates(self) -> tuple:
        return ()

    @property
    def normalized_observations(self) -> tuple:
        """Shared observations remain blocked pending verification."""
        return ()

def process_vienna_payload(
    payload: bytes,
) -> ViennaIngestionResult:
    """Process CSV without network or persistent storage."""

    parsed = parse_vienna_csv(payload)

    assessed = tuple(
        ViennaAssessedMeasurement(
            normalized=normalize_vienna_value(item),
            temporal=assess_vienna_timestamp(item),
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
        "missing": 0,
        "invalid": 0,
    }

    for item in assessed:

        numeric_counts[
            item.normalized.quality_status
        ] += 1

        temporal_counts[
            item.temporal.status
        ] += 1

    total = len(assessed)
    valid = numeric_counts["valid"]

    if sum(numeric_counts.values()) != total:
        raise RuntimeError("Numeric accounting mismatch")

    if sum(temporal_counts.values()) != total:
        raise RuntimeError("Temporal accounting mismatch")

    ratio = (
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

    quality = ViennaQualityReport(
        total=total,
        valid=valid,
        missing=numeric_counts["missing"],
        invalid=numeric_counts["invalid"],
        quarantined=numeric_counts["quarantined"],
        temporal_unverified=temporal_counts["unverified"],
        temporal_missing=temporal_counts["missing"],
        temporal_invalid=temporal_counts["invalid"],
        valid_ratio=ratio,
        status=status,
    )

    return ViennaIngestionResult(
        format_version=parsed.format_version,
        raw_file_timestamp=parsed.raw_file_timestamp,
        station_count=parsed.station_count,
        measurements=assessed,
        quality=quality,
    )
