"""Validated offline observations and provenance metadata."""

from dataclasses import dataclass

from citymind.ingestion.provider_calendar import provider_local_date
from datetime import datetime

from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
)

from citymind.ingestion.observation_schema import (
    NormalizedAirQualityObservation,
)

from citymind.ingestion.observation_identity import (
    observation_identity,
)

from citymind.ingestion.observation_freshness import (
    FreshnessAssessment,
    assess_observation_freshness,
)


@dataclass(frozen=True, slots=True)
class ProviderProvenance:
    """Declared source context, not proof of remote authenticity."""

    request: ProviderRequest

    def __post_init__(self) -> None:

        if type(self.request) is not ProviderRequest:
            raise TypeError("Invalid provenance request")

    @property
    def provider_id(self) -> ProviderId:
        return self.request.provider_id

    @property
    def retrieved_at(self) -> datetime:
        return self.request.retrieved_at

    @property
    def remote_origin_verified(self) -> bool:
        return False

    @property
    def license_verified(self) -> bool:
        return False


@dataclass(frozen=True, slots=True)
class ProviderObservation:
    """Revalidated observation with derived identity and freshness."""

    observation: NormalizedAirQualityObservation
    request: ProviderRequest

    def __post_init__(self) -> None:

        if type(self.request) is not ProviderRequest:
            raise TypeError("Invalid observation request")

        if type(self.observation) is not NormalizedAirQualityObservation:
            raise TypeError("Invalid normalized observation")

        if self.request.provider_id is not ProviderId.IZMIR:
            raise ValueError("Observation promotion blocked")

        if self.request.requested_date is None:
            raise ValueError("Izmir requested date required")

        # Revalidate instead of trusting an existing model instance.
        observation = NormalizedAirQualityObservation.model_validate(
            self.observation.model_dump(mode="python")
        )

        if observation.provider_id != self.request.provider_id.value:
            raise ValueError("Observation provider mismatch")

        if observation.city_id != "izmir":
            raise ValueError("Observation city mismatch")

        if observation.source_type != "physical_measurement":
            raise ValueError("Observation source mismatch")

        if observation.requested_date != self.request.requested_date:
            raise ValueError("Observation requested date mismatch")

        if observation.retrieved_at != self.request.retrieved_at:
            raise ValueError("Observation retrieval mismatch")

        if observation.observation_date > provider_local_date(
            self.request.provider_id.value,
            self.request.now,
        ):
            raise ValueError("Future observation date")

        object.__setattr__(
            self,
            "observation",
            observation,
        )

    @property
    def observation_id(self) -> str:

        return observation_identity(self.observation)

    @property
    def freshness(self) -> FreshnessAssessment:

        return assess_observation_freshness(
            self.observation,
            now=self.request.now,
        )

    @property
    def reporting_delay_days(self) -> int:

        return (
            self.request.requested_date
            - self.observation.observation_date
        ).days

    @property
    def eligible_for_live_alert(self) -> bool:
        return False
