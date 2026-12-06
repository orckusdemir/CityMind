"""Offline Izmir adapter for trusted synthetic test inputs."""

from dataclasses import dataclass

from citymind.ingestion.izmir_pipeline import (
    process_izmir_payload,
)

from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
    SourceType,
)

from citymind.ingestion.provider_capability import (
    validate_result_capability,
)

from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
    get_provider_attribution,
    validate_attribution,
    validate_data_usage,
)

from citymind.ingestion.provider_observation import (
    ProviderObservation,
)

from citymind.ingestion.provider_result import (
    ProviderQualitySummary,
    QualityUnit,
    UnifiedProviderResult,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class IzmirAdapter:
    """Map existing Izmir ingestion into the common contract.

    Origin declarations must come from trusted test callers.
    This adapter does not authenticate payload origin.
    """

    origin: DataOrigin
    purpose: DataUsagePurpose

    @property
    def provider_id(self) -> ProviderId:
        return ProviderId.IZMIR

    @property
    def source_type(self) -> SourceType:
        return SourceType.PHYSICAL_MEASUREMENT

    def __post_init__(self) -> None:

        validate_data_usage(
            self.provider_id,
            origin=self.origin,
            purpose=self.purpose,
        )

    def process_payload(
        self,
        payload: object,
        *,
        request: ProviderRequest,
    ) -> UnifiedProviderResult:

        validate_data_usage(
            self.provider_id,
            origin=self.origin,
            purpose=self.purpose,
        )

        if type(request) is not ProviderRequest:
            raise TypeError("Invalid provider request")

        if request.provider_id is not self.provider_id:
            raise ValueError("Provider request mismatch")

        request = ProviderRequest(
            provider_id=request.provider_id,
            requested_date=request.requested_date,
            retrieved_at=request.retrieved_at,
            now=request.now,
        )

        if request.requested_date is None:
            raise ValueError("Izmir requested date required")

        validate_attribution(
            self.provider_id,
            get_provider_attribution(self.provider_id),
        )

        native = process_izmir_payload(
            payload,
            requested_date=request.requested_date,
            retrieved_at=request.retrieved_at,
            now=request.now,
        )

        quality = native.quality

        if quality.provider_id != self.provider_id.value:
            raise ValueError("Native provider mismatch")

        if quality.city_id != "izmir":
            raise ValueError("Native city mismatch")

        if quality.eligible_for_live_alert_count != 0:
            raise ValueError("Native live alert promotion blocked")

        if native.live_alert_candidates:
            raise ValueError("Native live alert candidates blocked")

        summary = ProviderQualitySummary(
            unit=QualityUnit.RECORD,
            total=quality.total_records,
            valid=quality.valid_count,
            missing=quality.missing_count,
            invalid=quality.invalid_count,
            quarantined=quality.quarantined_count,
            rejected=quality.rejected_count,
            duplicates=quality.duplicate_count,
            conflicts=quality.conflict_count,
        )

        if summary.accepted != quality.accepted_count:
            raise ValueError("Accepted record accounting mismatch")

        if summary.status.value != quality.status:
            raise ValueError("Native quality status mismatch")

        observations = []

        for assessed in native.assessed_observations:

            item = ProviderObservation(
                observation=assessed.observation,
                request=request,
            )

            if item.observation_id != assessed.observation_id:
                raise ValueError("Observation identity mismatch")

            if item.freshness != assessed.freshness:
                raise ValueError("Observation freshness mismatch")

            observations.append(item)

        result = UnifiedProviderResult(
            request=request,
            city_id="izmir",
            source_type=self.source_type,
            quality=summary,
            observations=tuple(observations),
        )

        if (
            result.historical_candidates
            != native.historical_candidates
        ):
            raise ValueError("Historical candidate mismatch")

        validate_result_capability(result)

        return result
