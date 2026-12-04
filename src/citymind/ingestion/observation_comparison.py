"""Compare normalized observations without silent overwrites."""

from typing import Literal

from citymind.ingestion.observation_schema import (
    NormalizedAirQualityObservation,
)

from citymind.ingestion.observation_identity import (
    observation_identity,
)


ComparisonStatus = Literal[
    "distinct",
    "duplicate",
    "conflict",
]


def compare_observations(
    first: NormalizedAirQualityObservation,
    second: NormalizedAirQualityObservation,
) -> ComparisonStatus:
    """Classify the relationship between two observations."""

    first_id = observation_identity(first)
    second_id = observation_identity(second)

    if first_id != second_id:
        return "distinct"

    first_content = (
        first.schema_version,
        first.region_name,
        first.observation_date,
        first.value,
        first.unit,
        first.quality_status,
        first.eligible_for_live_alert,
    )

    second_content = (
        second.schema_version,
        second.region_name,
        second.observation_date,
        second.value,
        second.unit,
        second.quality_status,
        second.eligible_for_live_alert,
    )

    if first_content == second_content:
        return "duplicate"

    return "conflict"
