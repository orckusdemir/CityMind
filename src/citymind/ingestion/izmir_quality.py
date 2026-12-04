"""Deterministic quality reporting for Izmir observations."""

from dataclasses import dataclass, asdict
from typing import Literal

from citymind.ingestion.izmir_batch import BatchResult


BatchStatus = Literal[
    "empty",
    "clean",
    "degraded",
    "unusable",
]


@dataclass(frozen=True, slots=True)
class PollutantQuality:

    pollutant: str

    total: int

    valid: int

    missing: int

    invalid: int

    quarantined: int


@dataclass(frozen=True, slots=True)
class DataQualityReport:

    schema_version: int

    provider_id: str

    city_id: str

    status: BatchStatus

    total_records: int

    accepted_count: int

    valid_count: int

    missing_count: int

    invalid_count: int

    quarantined_count: int

    rejected_count: int

    duplicate_count: int

    conflict_count: int

    region_count: int

    pollutant_count: int

    valid_input_ratio: float | None

    valid_accepted_ratio: float | None

    eligible_for_live_alert_count: int

    pollutants: tuple[PollutantQuality, ...]

    def to_dict(self) -> dict:
        """Return a serializable quality report."""

        result = asdict(self)

        result["pollutants"] = [
            asdict(item)
            for item in self.pollutants
        ]

        return result


def build_quality_report(
    batch: BatchResult,
) -> DataQualityReport:
    """Summarize normalized observations without side effects."""

    if type(batch) is not BatchResult:
        raise TypeError("Expected BatchResult")

    if (
        batch.accepted_count
        + batch.rejected_count
        + batch.duplicate_count
        + batch.conflict_count
        != batch.total_records
    ):
        raise ValueError(
            "Invalid batch accounting"
        )

    counts = {
        "valid": 0,
        "missing": 0,
        "invalid": 0,
        "quarantined": 0,
    }

    regions = set()
    pollutant_counts = {}

    for observation in batch.observations:

        if (
            observation.city_id != "izmir"
            or observation.provider_id
            != "izmir_municipality"
        ):
            raise ValueError(
                "Unexpected observation source"
            )

        quality = observation.quality_status

        counts[quality] += 1

        regions.add(observation.region_id)

        current = pollutant_counts.setdefault(
            observation.pollutant,
            {
                "valid": 0,
                "missing": 0,
                "invalid": 0,
                "quarantined": 0,
            },
        )

        current[quality] += 1

    valid = counts["valid"]

    if batch.total_records == 0:
        status = "empty"

    elif valid == 0:
        status = "unusable"

    elif valid == batch.total_records:
        status = "clean"

    else:
        status = "degraded"

    pollutants = tuple(
        PollutantQuality(
            pollutant=name,
            total=sum(values.values()),
            **values,
        )
        for name, values in sorted(
            pollutant_counts.items()
        )
    )

    return DataQualityReport(
        schema_version=1,
        provider_id="izmir_municipality",
        city_id="izmir",
        status=status,
        total_records=batch.total_records,
        accepted_count=batch.accepted_count,
        valid_count=valid,
        missing_count=counts["missing"],
        invalid_count=counts["invalid"],
        quarantined_count=counts["quarantined"],
        rejected_count=batch.rejected_count,
        duplicate_count=batch.duplicate_count,
        conflict_count=batch.conflict_count,
        region_count=len(regions),
        pollutant_count=len(pollutant_counts),
        valid_input_ratio=(
            round(valid / batch.total_records, 6)
            if batch.total_records
            else None
        ),
        valid_accepted_ratio=(
            round(valid / batch.accepted_count, 6)
            if batch.accepted_count
            else None
        ),
        eligible_for_live_alert_count=sum(
            observation.eligible_for_live_alert
            for observation in batch.observations
        ),
        pollutants=pollutants,
    )
