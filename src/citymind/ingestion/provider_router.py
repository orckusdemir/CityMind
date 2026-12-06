"""Fail-closed router for trusted synthetic offline payloads.

This module performs no network requests and grants no
operational permissions. Origin declarations are not proof
of actual payload provenance.
"""

from dataclasses import dataclass
from types import MappingProxyType

from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
)

from citymind.ingestion.provider_adapters.izmir import (
    IzmirAdapter,
)

from citymind.ingestion.provider_adapters.vienna import (
    ViennaAdapter,
)

from citymind.ingestion.provider_adapters.barcelona import (
    BarcelonaAdapter,
)

from citymind.ingestion.provider_capability import (
    get_provider_capability,
    validate_result_capability,
)

from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
    get_provider_attribution,
    validate_attribution,
    validate_data_usage,
)

from citymind.ingestion.provider_result import (
    ProviderQualitySummary,
    ProviderTemporalSummary,
    ProviderRestrictions,
    UnifiedProviderResult,
)

from citymind.ingestion.provider_observation import (
    ProviderObservation,
)

_ADAPTER_TYPES = MappingProxyType({
    ProviderId.IZMIR: IzmirAdapter,
    ProviderId.VIENNA: ViennaAdapter,
    ProviderId.BARCELONA: BarcelonaAdapter,
})

class ProviderRoutingError(ValueError):
    """Raised when a router invariant is violated."""

def _validate_request(
    request: ProviderRequest,
) -> ProviderRequest:

    if type(request) is not ProviderRequest:
        raise TypeError("Invalid provider request")

    return ProviderRequest(
        provider_id=request.provider_id,
        requested_date=request.requested_date,
        retrieved_at=request.retrieved_at,
        now=request.now,
    )

def _validate_result(
    result: UnifiedProviderResult,
    *,
    request: ProviderRequest,
) -> UnifiedProviderResult:

    if type(result) is not UnifiedProviderResult:
        raise TypeError("Invalid provider result")

    result_request = _validate_request(result.request)

    if result_request.provider_id is not request.provider_id:
        raise ProviderRoutingError(
            "Result provider mismatch"
        )

    if result_request != request:
        raise ProviderRoutingError(
            "Result request mismatch"
        )

    if type(result.restrictions) is not ProviderRestrictions:
        raise ProviderRoutingError(
            "Invalid result restrictions"
        )

    if type(result.quality) is not ProviderQualitySummary:
        raise TypeError("Invalid result quality")

    quality = ProviderQualitySummary(
        unit=result.quality.unit,
        total=result.quality.total,
        valid=result.quality.valid,
        missing=result.quality.missing,
        invalid=result.quality.invalid,
        quarantined=result.quality.quarantined,
        rejected=result.quality.rejected,
        duplicates=result.quality.duplicates,
        conflicts=result.quality.conflicts,
    )

    temporal = None

    if result.temporal is not None:

        if type(result.temporal) is not ProviderTemporalSummary:
            raise TypeError("Invalid result temporal summary")

        temporal = ProviderTemporalSummary(
            total=result.temporal.total,
            verified=result.temporal.verified,
            unverified=result.temporal.unverified,
            missing=result.temporal.missing,
            invalid=result.temporal.invalid,
        )

    if type(result.observations) is not tuple:
        raise TypeError("Invalid result observations")

    observations = []

    for item in result.observations:

        if type(item) is not ProviderObservation:
            raise TypeError("Invalid result observation")

        item_request = _validate_request(item.request)

        if item_request != request:
            raise ProviderRoutingError(
                "Observation request mismatch"
            )

        observations.append(
            ProviderObservation(
                observation=item.observation,
                request=request,
            )
        )

    validate_result_capability(result)

    validated = UnifiedProviderResult(
        request=request,
        city_id=result.city_id,
        source_type=result.source_type,
        quality=quality,
        temporal=temporal,
        possible_truncation=result.possible_truncation,
        observations=tuple(observations),
    )

    validate_result_capability(validated)

    if validated.provenance.remote_origin_verified is not False:
        raise ProviderRoutingError(
            "Unexpected remote origin verification"
        )

    if validated.provenance.license_verified is not False:
        raise ProviderRoutingError(
            "Unexpected license verification"
        )

    if validated.live_alert_candidates:
        raise ProviderRoutingError(
            "Live alert promotion blocked"
        )

    return validated

@dataclass(frozen=True, slots=True, kw_only=True)
class ProviderRouter:
    """Dispatch only to canonical offline city adapters."""

    origin: DataOrigin
    purpose: DataUsagePurpose

    def __post_init__(self) -> None:

        if type(self.origin) is not DataOrigin:
            raise TypeError("Invalid data origin")

        if type(self.purpose) is not DataUsagePurpose:
            raise TypeError("Invalid data usage purpose")

        for provider_id in ProviderId:

            validate_data_usage(
                provider_id,
                origin=self.origin,
                purpose=self.purpose,
            )

    def process_payload(
        self,
        payload: object,
        *,
        request: ProviderRequest,
    ) -> UnifiedProviderResult:

        request = _validate_request(request)

        provider_id = request.provider_id

        validate_data_usage(
            provider_id,
            origin=self.origin,
            purpose=self.purpose,
        )

        capability = get_provider_capability(provider_id)

        if capability.supports_offline_processing is not True:
            raise ProviderRoutingError(
                "Offline processing unsupported"
            )

        if capability.supports_requested_date:

            if request.requested_date is None:
                raise ProviderRoutingError(
                    "Requested date required"
                )

        elif request.requested_date is not None:

            raise ProviderRoutingError(
                "Requested date unsupported"
            )

        validate_attribution(
            provider_id,
            get_provider_attribution(provider_id),
        )

        adapter_type = _ADAPTER_TYPES.get(provider_id)

        if adapter_type is None:
            raise ProviderRoutingError(
                "Provider adapter unavailable"
            )

        adapter = adapter_type(
            origin=self.origin,
            purpose=self.purpose,
        )

        if adapter.provider_id is not provider_id:
            raise ProviderRoutingError(
                "Adapter provider mismatch"
            )

        if adapter.source_type is not capability.source_type:
            raise ProviderRoutingError(
                "Adapter source type mismatch"
            )

        result = adapter.process_payload(
            payload,
            request=request,
        )

        return _validate_result(
            result,
            request=request,
        )
