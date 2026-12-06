"""Offline Vienna adapter for trusted synthetic CSV inputs."""

from collections import Counter
from dataclasses import dataclass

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

from citymind.ingestion.provider_result import (
    ProviderQualitySummary,
    ProviderTemporalSummary,
    QualityUnit,
    UnifiedProviderResult,
)

from citymind.ingestion.vienna_csv_parser import (
    POLLUTANT_COLUMNS,
    ViennaCSVError,
)

from citymind.ingestion.vienna_pipeline import (
    process_vienna_payload,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class ViennaAdapter:
    """Map Vienna CSV processing into the common contract.

    Origin declarations must come from trusted test callers.
    Temporal semantics and operational permissions remain
    unverified and blocked.
    """

    origin: DataOrigin
    purpose: DataUsagePurpose

    @property
    def provider_id(self) -> ProviderId:
        return ProviderId.VIENNA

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

        if request.requested_date is not None:
            raise ValueError("Vienna requested date unsupported")

        if type(payload) is not bytes:
            raise ViennaCSVError("Expected CSV bytes")

        validate_attribution(
            self.provider_id,
            get_provider_attribution(self.provider_id),
        )

        native = process_vienna_payload(payload)

        quality = native.quality

        if native.historical_candidates:
            raise ValueError("Native historical promotion blocked")

        if native.live_alert_candidates:
            raise ValueError("Native live alert promotion blocked")

        if native.normalized_observations:
            raise ValueError("Native observation promotion blocked")

        if (
            type(native.station_count) is not int
            or native.station_count < 0
        ):
            raise ValueError("Invalid native station count")

        if len(native.measurements) != quality.total:
            raise ValueError("Native measurement accounting mismatch")

        if (
            native.station_count * len(POLLUTANT_COLUMNS)
            != quality.total
        ):
            raise ValueError("Native station accounting mismatch")

        numeric_counts = Counter()
        temporal_counts = Counter()

        for item in native.measurements:

            if item.eligible_for_historical_analysis is not False:
                raise ValueError("Historical promotion blocked")

            if item.eligible_for_live_alert is not False:
                raise ValueError("Live alert promotion blocked")

            if item.temporal.measured_at is not None:
                raise ValueError("Measurement time promotion blocked")

            if (
                item.temporal.eligible_for_historical_analysis
                is not False
            ):
                raise ValueError("Temporal historical promotion blocked")

            if item.temporal.eligible_for_live_alert is not False:
                raise ValueError("Temporal live alert promotion blocked")

            numeric_status = item.normalized.quality_status
            temporal_status = item.temporal.status

            if numeric_status not in (
                "valid",
                "missing",
                "invalid",
                "quarantined",
            ):
                raise ValueError("Unexpected numeric status")

            if temporal_status not in (
                "unverified",
                "missing",
                "invalid",
            ):
                raise ValueError("Unexpected temporal status")

            numeric_counts[numeric_status] += 1
            temporal_counts[temporal_status] += 1

        summary = ProviderQualitySummary(
            unit=QualityUnit.MEASUREMENT,
            total=quality.total,
            valid=quality.valid,
            missing=quality.missing,
            invalid=quality.invalid,
            quarantined=quality.quarantined,
        )

        temporal = ProviderTemporalSummary(
            total=quality.total,
            verified=0,
            unverified=quality.temporal_unverified,
            missing=quality.temporal_missing,
            invalid=quality.temporal_invalid,
        )

        for name in (
            "valid",
            "missing",
            "invalid",
            "quarantined",
        ):
            if numeric_counts[name] != getattr(summary, name):
                raise ValueError("Native numeric count mismatch")

        for name in (
            "unverified",
            "missing",
            "invalid",
        ):
            if temporal_counts[name] != getattr(temporal, name):
                raise ValueError("Native temporal count mismatch")

        if summary.status.value != quality.status:
            raise ValueError("Native quality status mismatch")

        expected_native_ratio = (
            summary.valid_ratio
            if summary.total
            else 0.0
        )

        if quality.valid_ratio != expected_native_ratio:
            raise ValueError("Native valid ratio mismatch")

        result = UnifiedProviderResult(
            request=request,
            city_id="vienna",
            source_type=self.source_type,
            quality=summary,
            temporal=temporal,
            observations=(),
        )

        validate_result_capability(result)

        return result
