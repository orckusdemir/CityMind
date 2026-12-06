"""Conservative offline provider freshness diagnostics.

Calendar delay is not exact measurement age.
Temporal metadata does not authorize operational use.
"""

from dataclasses import dataclass, replace
from enum import Enum

from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
)

from citymind.ingestion.provider_calendar import (
    provider_local_date,
)

from citymind.ingestion.provider_capability import (
    TemporalProfile,
    get_provider_capability,
    validate_result_capability,
)

from citymind.ingestion.provider_observation import (
    ProviderObservation,
)

from citymind.ingestion.provider_result import (
    ProviderQualitySummary,
    ProviderTemporalSummary,
    ProviderRestrictions,
    UnifiedProviderResult,
)


class ProviderFreshnessStatus(str, Enum):

    EMPTY = "empty"
    UNUSABLE = "unusable"
    UNKNOWN = "unknown"


def _validated_snapshot(
    result: UnifiedProviderResult,
) -> UnifiedProviderResult:

    if type(result) is not UnifiedProviderResult:
        raise TypeError("Invalid provider result")

    if type(result.request) is not ProviderRequest:
        raise TypeError("Invalid provider request")

    if type(result.quality) is not ProviderQualitySummary:
        raise TypeError("Invalid provider quality")

    if type(result.restrictions) is not ProviderRestrictions:
        raise TypeError("Invalid result restrictions")

    if type(result.observations) is not tuple:
        raise TypeError("Invalid result observations")

    for name in (
        "network_authorized",
        "live_alert_allowed",
        "persistence_allowed",
        "redistribution_allowed",
        "historical_use_authorized",
    ):
        if getattr(result.restrictions, name) is not False:
            raise ValueError(
                f"Unexpected operational permission: {name}"
            )

    request = replace(result.request)
    quality = replace(result.quality)

    temporal = result.temporal

    if temporal is not None:

        if type(temporal) is not ProviderTemporalSummary:
            raise TypeError("Invalid temporal summary")

        temporal = replace(temporal)

    observations = []

    for item in result.observations:

        if type(item) is not ProviderObservation:
            raise TypeError("Invalid provider observation")

        if type(item.request) is not ProviderRequest:
            raise TypeError("Invalid observation request")

        item_request = replace(item.request)

        if item_request != request:
            raise ValueError("Observation request mismatch")

        observations.append(
            ProviderObservation(
                observation=item.observation,
                request=request,
            )
        )

    snapshot = UnifiedProviderResult(
        request=request,
        city_id=result.city_id,
        source_type=result.source_type,
        quality=quality,
        temporal=temporal,
        possible_truncation=result.possible_truncation,
        observations=tuple(observations),
    )

    validate_result_capability(snapshot)

    return snapshot


@dataclass(frozen=True, slots=True, kw_only=True)
class ProviderFreshnessAssessment:

    result: UnifiedProviderResult

    def __post_init__(self) -> None:

        snapshot = _validated_snapshot(self.result)

        if (
            snapshot.provider_id is ProviderId.IZMIR
            and snapshot.temporal is not None
        ):
            raise ValueError(
                "Unexpected Izmir temporal summary"
            )

        for item in snapshot.observations:

            freshness = item.freshness

            if freshness.status not in (
                "unknown",
                "unusable",
            ):
                raise ValueError(
                    "Unexpected observation freshness"
                )

            if freshness.age_seconds is not None:
                raise ValueError(
                    "Exact measurement age unsupported"
                )

            if freshness.eligible_for_live_alert is not False:
                raise ValueError(
                    "Live alert promotion blocked"
                )

            if item.reporting_delay_days < 0:
                raise ValueError(
                    "Negative reporting delay"
                )

        object.__setattr__(
            self,
            "result",
            snapshot,
        )

    @property
    def provider_id(self) -> ProviderId:

        return self.result.provider_id

    @property
    def temporal_profile(self) -> TemporalProfile:

        return get_provider_capability(
            self.provider_id
        ).temporal_profile

    @property
    def status(self) -> ProviderFreshnessStatus:

        if self.result.quality.total == 0:
            return ProviderFreshnessStatus.EMPTY

        if self.result.quality.valid == 0:
            return ProviderFreshnessStatus.UNUSABLE

        return ProviderFreshnessStatus.UNKNOWN

    @property
    def temporal_summary(
        self,
    ) -> ProviderTemporalSummary | None:

        return self.result.temporal

    @property
    def valid_observations(
        self,
    ) -> tuple[ProviderObservation, ...]:

        return tuple(
            item
            for item in self.result.observations
            if item.observation.quality_status == "valid"
        )

    @property
    def date_only_valid_count(self) -> int:

        return len(self.valid_observations)

    @property
    def reporting_delays_days(self) -> tuple[int, ...]:

        return tuple(
            item.reporting_delay_days
            for item in self.valid_observations
        )

    @property
    def minimum_reporting_delay_days(self) -> int | None:

        return min(
            self.reporting_delays_days,
            default=None,
        )

    @property
    def maximum_reporting_delay_days(self) -> int | None:

        return max(
            self.reporting_delays_days,
            default=None,
        )

    @property
    def delayed_valid_count(self) -> int:

        return sum(
            delay > 0
            for delay in self.reporting_delays_days
        )

    @property
    def calendar_ages_days(self) -> tuple[int, ...]:

        local_day = provider_local_date(
            self.provider_id.value,
            self.result.request.now,
        )

        return tuple(
            (
                local_day
                - item.observation.observation_date
            ).days
            for item in self.valid_observations
        )

    @property
    def maximum_calendar_age_days(self) -> int | None:

        return max(
            self.calendar_ages_days,
            default=None,
        )

    @property
    def historical_candidate_count(self) -> int:

        return len(
            self.result.historical_candidates
        )

    @property
    def exact_measurement_age_seconds(self) -> None:

        return None

    @property
    def exact_measurement_time_verified(self) -> bool:

        return False

    @property
    def freshness_verified(self) -> bool:

        return False

    @property
    def historical_use_authorized(self) -> bool:

        return False

    @property
    def operational_use_authorized(self) -> bool:

        return False

    @property
    def live_alert_allowed(self) -> bool:

        return False


def assess_provider_freshness(
    result: UnifiedProviderResult,
) -> ProviderFreshnessAssessment:

    return ProviderFreshnessAssessment(
        result=result,
    )
