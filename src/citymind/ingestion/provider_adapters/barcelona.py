"""Offline Barcelona adapter for trusted synthetic JSON inputs."""

from collections import Counter
from dataclasses import dataclass
from datetime import date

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

from citymind.ingestion.barcelona_json_parser import (
    BarcelonaJSONError,
    HOURLY_FIELDS,
    MAX_RECORDS,
)

from citymind.ingestion.barcelona_pipeline import (
    process_barcelona_payload,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class BarcelonaAdapter:
    """Map bounded synthetic JSON into the common contract.

    Origin declarations must come from trusted test callers.
    Temporal promotion and operational permissions remain blocked.
    """

    origin: DataOrigin
    purpose: DataUsagePurpose

    @property
    def provider_id(self) -> ProviderId:
        return ProviderId.BARCELONA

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
            raise ValueError("Barcelona requested date required")

        if type(payload) is not bytes:
            raise BarcelonaJSONError("Expected JSON bytes")

        validate_attribution(
            self.provider_id,
            get_provider_attribution(self.provider_id),
        )

        native = process_barcelona_payload(
            payload,
            request.requested_date,
        )

        quality = native.quality

        if (
            type(native.requested_date) is not date
            or native.requested_date != request.requested_date
        ):
            raise ValueError("Native requested date mismatch")

        if native.historical_candidates:
            raise ValueError("Native historical promotion blocked")

        if native.live_alert_candidates:
            raise ValueError("Native live alert promotion blocked")

        if native.normalized_observations:
            raise ValueError("Native observation promotion blocked")

        if (
            type(native.record_count) is not int
            or not 0 <= native.record_count <= MAX_RECORDS
        ):
            raise ValueError("Invalid native record count")

        if (
            type(native.station_count) is not int
            or not 0 <= native.station_count <= native.record_count
        ):
            raise ValueError("Invalid native station count")

        if native.record_count and not native.station_count:
            raise ValueError("Native station accounting mismatch")

        if type(native.possible_truncation) is not bool:
            raise ValueError("Invalid native truncation flag")

        if native.possible_truncation != (
            native.record_count == MAX_RECORDS
        ):
            raise ValueError("Native truncation mismatch")

        if len(HOURLY_FIELDS) != 24:
            raise ValueError("Unexpected hourly field contract")

        if len(native.measurements) != quality.total:
            raise ValueError("Native measurement accounting mismatch")

        if native.record_count * 24 != quality.total:
            raise ValueError("Native hourly accounting mismatch")

        numeric_counts = Counter()
        temporal_counts = Counter()
        missing_counts = Counter()

        for item in native.measurements:

            if item.eligible_for_historical_analysis is not False:
                raise ValueError("Historical promotion blocked")

            if item.eligible_for_live_alert is not False:
                raise ValueError("Live alert promotion blocked")

            temporal = item.temporal

            if temporal.measured_at is not None:
                raise ValueError("Measurement time promotion blocked")

            if temporal.eligible_for_historical_analysis is not False:
                raise ValueError("Temporal historical promotion blocked")

            if temporal.eligible_for_live_alert is not False:
                raise ValueError("Temporal live alert promotion blocked")

            if (
                type(temporal.source_date) is not date
                or temporal.source_date != request.requested_date
            ):
                raise ValueError("Measurement source date mismatch")

            numeric_status = item.normalized.quality_status
            temporal_status = temporal.status

            if numeric_status not in (
                "valid",
                "missing",
                "invalid",
                "quarantined",
            ):
                raise ValueError("Unexpected numeric status")

            if temporal_status not in (
                "unverified",
                "invalid",
            ):
                raise ValueError("Unexpected temporal status")

            numeric_counts[numeric_status] += 1
            temporal_counts[temporal_status] += 1

            if numeric_status == "missing":

                reason = item.normalized.reason

                if reason not in (
                    "hour_field_absent",
                    "explicit_null",
                    "blank_measurement",
                ):
                    raise ValueError("Unexpected missing reason")

                missing_counts[reason] += 1

        summary = ProviderQualitySummary(
            unit=QualityUnit.HOURLY_MEASUREMENT,
            total=quality.total,
            valid=quality.valid,
            missing=quality.missing,
            invalid=quality.invalid,
            quarantined=quality.quarantined,
        )

        temporal_summary = ProviderTemporalSummary(
            total=quality.total,
            verified=0,
            unverified=quality.temporal_unverified,
            missing=0,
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

        for name in ("unverified", "invalid"):

            if temporal_counts[name] != getattr(
                temporal_summary,
                name,
            ):
                raise ValueError("Native temporal count mismatch")

        missing_mapping = {
            "hour_field_absent": quality.absent_hour_fields,
            "explicit_null": quality.explicit_null_fields,
            "blank_measurement": quality.blank_measurements,
        }

        for reason, count in missing_mapping.items():

            if type(count) is not int or count < 0:
                raise ValueError("Invalid missing field count")

            if missing_counts[reason] != count:
                raise ValueError("Native missing field count mismatch")

        if sum(missing_mapping.values()) != summary.missing:
            raise ValueError("Native missing accounting mismatch")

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
            city_id="barcelona",
            source_type=self.source_type,
            quality=summary,
            temporal=temporal_summary,
            possible_truncation=native.possible_truncation,
            observations=(),
        )

        validate_result_capability(result)

        return result
