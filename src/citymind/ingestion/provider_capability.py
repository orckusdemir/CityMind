"""Immutable capability catalog for offline city providers.

Capabilities describe supported data characteristics.
They do not grant network, license or operational permissions.
"""

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType

from citymind.ingestion.provider_interface import (
    ProviderId,
    SourceType,
)

from citymind.ingestion.provider_result import (
    QualityUnit,
    UnifiedProviderResult,
)


class PayloadFormat(str, Enum):
    JSON = "json"
    CSV = "csv"


class TemporalProfile(str, Enum):
    DAILY_DATE_ONLY = "daily_date_only"
    UNVERIFIED = "unverified"
    HOURLY_FIELDS_UNVERIFIED = "hourly_fields_unverified"


@dataclass(frozen=True, slots=True)
class ProviderCapability:

    provider_id: ProviderId
    city_id: str
    country_code: str
    source_type: SourceType
    payload_format: PayloadFormat
    temporal_profile: TemporalProfile
    quality_unit: QualityUnit

    supports_requested_date: bool
    supports_normalized_observations: bool
    supports_historical_candidates: bool

    @property
    def supports_offline_processing(self) -> bool:
        return True

    @property
    def exact_measurement_time_verified(self) -> bool:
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

    @property
    def network_authorized(self) -> bool:
        return False

    @property
    def license_verified(self) -> bool:
        return False


_CAPABILITIES = MappingProxyType({

    ProviderId.IZMIR: ProviderCapability(
        provider_id=ProviderId.IZMIR,
        city_id="izmir",
        country_code="TR",
        source_type=SourceType.PHYSICAL_MEASUREMENT,
        payload_format=PayloadFormat.JSON,
        temporal_profile=TemporalProfile.DAILY_DATE_ONLY,
        quality_unit=QualityUnit.RECORD,
        supports_requested_date=True,
        supports_normalized_observations=True,
        supports_historical_candidates=True,
    ),

    ProviderId.VIENNA: ProviderCapability(
        provider_id=ProviderId.VIENNA,
        city_id="vienna",
        country_code="AT",
        source_type=SourceType.PHYSICAL_MEASUREMENT,
        payload_format=PayloadFormat.CSV,
        temporal_profile=TemporalProfile.UNVERIFIED,
        quality_unit=QualityUnit.MEASUREMENT,
        supports_requested_date=False,
        supports_normalized_observations=False,
        supports_historical_candidates=False,
    ),

    ProviderId.BARCELONA: ProviderCapability(
        provider_id=ProviderId.BARCELONA,
        city_id="barcelona",
        country_code="ES",
        source_type=SourceType.PHYSICAL_MEASUREMENT,
        payload_format=PayloadFormat.JSON,
        temporal_profile=(
            TemporalProfile.HOURLY_FIELDS_UNVERIFIED
        ),
        quality_unit=QualityUnit.HOURLY_MEASUREMENT,
        supports_requested_date=True,
        supports_normalized_observations=False,
        supports_historical_candidates=False,
    ),
})


def get_provider_capability(
    provider_id: ProviderId,
) -> ProviderCapability:

    if type(provider_id) is not ProviderId:
        raise TypeError("Invalid provider identity")

    return _CAPABILITIES[provider_id]


def list_provider_capabilities() -> tuple[
    ProviderCapability, ...
]:

    return tuple(_CAPABILITIES.values())


def validate_result_capability(
    result: UnifiedProviderResult,
) -> None:
    """Reject results incompatible with the canonical catalog."""

    if type(result) is not UnifiedProviderResult:
        raise TypeError("Invalid provider result")

    capability = get_provider_capability(
        result.provider_id
    )

    if result.city_id != capability.city_id:
        raise ValueError("Provider city mismatch")

    if result.source_type is not capability.source_type:
        raise ValueError("Provider source type mismatch")

    if result.quality.unit is not capability.quality_unit:
        raise ValueError("Provider quality unit mismatch")

    if capability.supports_requested_date:

        if result.request.requested_date is None:
            raise ValueError("Requested date required")

    elif result.request.requested_date is not None:

        raise ValueError("Requested date unsupported")

    if (
        result.observations
        and not capability.supports_normalized_observations
    ):
        raise ValueError("Observation promotion blocked")

    if capability.supports_normalized_observations:

        if not result.observation_coverage_complete:
            raise ValueError("Incomplete observation coverage")

    if (
        result.historical_candidates
        and not capability.supports_historical_candidates
    ):
        raise ValueError("Historical candidates blocked")

    if result.live_alert_candidates:
        raise ValueError("Live alerts blocked")

    if (
        result.temporal is not None
        and result.temporal.verified != 0
        and not capability.exact_measurement_time_verified
    ):
        raise ValueError("Temporal verification unsupported")

    for item in result.observations:

        if item.observation.country_code != capability.country_code:
            raise ValueError("Observation country mismatch")

        if item.observation.source_type != capability.source_type.value:
            raise ValueError("Observation source mismatch")

    restrictions = result.restrictions

    for name in (
        "network_authorized",
        "live_alert_allowed",
        "persistence_allowed",
        "redistribution_allowed",
        "historical_use_authorized",
    ):

        if getattr(restrictions, name) is not False:
            raise ValueError(
                f"Unexpected operational permission: {name}"
            )
