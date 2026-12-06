"""Offline multi-pollutant diagnostics.

Parser support does not establish data availability.
Unverified observations are never promoted.
Different pollutants and averaging periods are not pooled.
"""

from dataclasses import dataclass
from datetime import date
from statistics import mean

from citymind.city_registry import get_city_config
from citymind.ingestion.provider_interface import ProviderId
from citymind.ingestion.provider_result import UnifiedProviderResult
from citymind.ingestion.provider_assessment import (
    assess_provider_result,
)
from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
)
from citymind.ingestion.izmir_normalizer import (
    POLLUTANT_MAPPING as IZMIR_MAPPING,
)
from citymind.ingestion.vienna_csv_parser import (
    POLLUTANT_COLUMNS,
)
from citymind.ingestion.barcelona_normalizer import (
    POLLUTANT_MAPPING as BARCELONA_MAPPING,
)
from citymind.ingestion.observation_comparison import (
    compare_observations,
)
from citymind.ingestion.observation_identity import (
    observation_identity,
)


def supported_pollutants(city_id: str) -> tuple[str, ...]:
    config = get_city_config(city_id)

    if config.provider_id is ProviderId.IZMIR:
        pollutants = IZMIR_MAPPING.values()

    elif config.provider_id is ProviderId.VIENNA:
        pollutants = (
            column.pollutant
            for column in POLLUTANT_COLUMNS
        )

    elif config.provider_id is ProviderId.BARCELONA:
        pollutants = BARCELONA_MAPPING.values()

    else:
        raise ValueError("Unsupported provider")

    return tuple(sorted(set(pollutants)))


@dataclass(frozen=True, slots=True)
class PollutantSummary:
    pollutant: str
    observation_date: date
    averaging_period: str
    source_type: str
    unit: str
    total: int
    valid: int
    missing: int
    invalid: int
    quarantined: int
    minimum: float | None
    maximum: float | None
    arithmetic_mean: float | None


@dataclass(frozen=True, slots=True)
class MultiPollutantReport:
    city_id: str
    provider_id: ProviderId
    supported_pollutants: tuple[str, ...]
    summaries: tuple[PollutantSummary, ...]
    observation_coverage_complete: bool
    possible_truncation: bool

    @property
    def observed_pollutants(self) -> tuple[str, ...]:
        return tuple(sorted({
            item.pollutant for item in self.summaries
        }))

    @property
    def pollutants_without_observations(
        self,
    ) -> tuple[str, ...]:
        return tuple(
            pollutant
            for pollutant in self.supported_pollutants
            if pollutant not in self.observed_pollutants
        )

    @property
    def cross_city_comparison_authorized(self) -> bool:
        return False

    @property
    def operational_use_authorized(self) -> bool:
        return False

    @property
    def live_alert_allowed(self) -> bool:
        return False

    @property
    def persistence_allowed(self) -> bool:
        return False

    @property
    def redistribution_allowed(self) -> bool:
        return False

    @property
    def historical_use_authorized(self) -> bool:
        return False


def analyze_pollutants(
    result: UnifiedProviderResult,
    *,
    origin: DataOrigin,
    purpose: DataUsagePurpose,
) -> MultiPollutantReport:

    assessment = assess_provider_result(
        result,
        origin=origin,
        purpose=purpose,
    )

    snapshot = assessment.result
    config = get_city_config(snapshot.city_id)

    if config.provider_id is not snapshot.provider_id:
        raise ValueError("City provider mismatch")

    supported = supported_pollutants(snapshot.city_id)

    groups = {}
    seen = {}

    for observation in snapshot.normalized_observations:

        if observation.pollutant not in supported:
            raise ValueError("Unsupported pollutant")

        identity = observation_identity(observation)

        if identity in seen:
            relationship = compare_observations(
                seen[identity],
                observation,
            )

            if relationship != "distinct":
                raise ValueError(
                    "Repeated observation identity"
                )

            raise ValueError("Observation identity collision")

        seen[identity] = observation

        key = (
            observation.pollutant,
            observation.observation_date,
            observation.averaging_period,
            observation.source_type,
            observation.unit,
        )

        groups.setdefault(key, []).append(observation)

    summaries = []

    for key, observations in sorted(groups.items()):

        values = [
            item.value
            for item in observations
            if item.quality_status == "valid"
        ]

        summaries.append(
            PollutantSummary(
                pollutant=key[0],
                observation_date=key[1],
                averaging_period=key[2],
                source_type=key[3],
                unit=key[4],
                total=len(observations),
                valid=len(values),
                missing=sum(
                    item.quality_status == "missing"
                    for item in observations
                ),
                invalid=sum(
                    item.quality_status == "invalid"
                    for item in observations
                ),
                quarantined=sum(
                    item.quality_status == "quarantined"
                    for item in observations
                ),
                minimum=min(values) if values else None,
                maximum=max(values) if values else None,
                arithmetic_mean=(
                    mean(values) if values else None
                ),
            )
        )

    return MultiPollutantReport(
        city_id=snapshot.city_id,
        provider_id=snapshot.provider_id,
        supported_pollutants=supported,
        summaries=tuple(summaries),
        observation_coverage_complete=(
            snapshot.observation_coverage_complete
        ),
        possible_truncation=snapshot.possible_truncation,
    )
