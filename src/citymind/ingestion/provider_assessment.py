"""Unified offline provider diagnostics.

Quality and freshness remain independent.
An origin declaration does not verify actual data provenance.
No operational permissions are granted.
"""

from dataclasses import dataclass, field

from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
)
from citymind.ingestion.provider_result import (
    UnifiedProviderResult,
)
from citymind.ingestion.provider_quality import (
    ProviderQualityAssessment,
    assess_provider_quality,
)
from citymind.ingestion.provider_freshness import (
    ProviderFreshnessAssessment,
    assess_provider_freshness,
)
from citymind.ingestion.provider_capability import (
    ProviderCapability,
    get_provider_capability,
)
from citymind.ingestion.provider_license import (
    AttributionMetadata,
    DataOrigin,
    DataUsagePurpose,
    get_provider_attribution,
    validate_attribution,
    validate_data_usage,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class ProviderAssessment:
    """Combined diagnostics for trusted offline fixtures."""

    result: UnifiedProviderResult
    origin: DataOrigin
    purpose: DataUsagePurpose

    quality: ProviderQualityAssessment = field(init=False)
    freshness: ProviderFreshnessAssessment = field(init=False)

    def __post_init__(self) -> None:

        if type(self.result) is not UnifiedProviderResult:
            raise TypeError("Invalid provider result")

        if type(self.result.request) is not ProviderRequest:
            raise TypeError("Invalid provider request")

        provider_id = self.result.request.provider_id

        validate_data_usage(
            provider_id,
            origin=self.origin,
            purpose=self.purpose,
        )

        attribution = get_provider_attribution(provider_id)

        validate_attribution(provider_id, attribution)

        freshness = assess_provider_freshness(self.result)
        snapshot = freshness.result

        quality = assess_provider_quality(
            provider_id=snapshot.provider_id,
            quality=snapshot.quality,
            possible_truncation=snapshot.possible_truncation,
        )

        object.__setattr__(self, "result", snapshot)
        object.__setattr__(self, "quality", quality)
        object.__setattr__(self, "freshness", freshness)

    @property
    def schema_version(self) -> int:
        return 1

    @property
    def provider_id(self) -> ProviderId:
        return self.result.provider_id

    @property
    def city_id(self) -> str:
        return self.result.city_id

    @property
    def capability(self) -> ProviderCapability:
        return get_provider_capability(self.provider_id)

    @property
    def attribution(self) -> AttributionMetadata:
        return get_provider_attribution(self.provider_id)

    @property
    def has_quality_issues(self) -> bool:
        return self.quality.has_quality_issues

    @property
    def possible_truncation(self) -> bool:
        return self.result.possible_truncation

    @property
    def remote_origin_verified(self) -> bool:
        return False

    @property
    def license_verified(self) -> bool:
        return False

    @property
    def operational_use_authorized(self) -> bool:
        return False

    @property
    def network_authorized(self) -> bool:
        return False

    @property
    def historical_use_authorized(self) -> bool:
        return False

    @property
    def persistence_allowed(self) -> bool:
        return False

    @property
    def redistribution_allowed(self) -> bool:
        return False

    @property
    def live_alert_allowed(self) -> bool:
        return False


def assess_provider_result(
    result: UnifiedProviderResult,
    *,
    origin: DataOrigin,
    purpose: DataUsagePurpose,
) -> ProviderAssessment:

    return ProviderAssessment(
        result=result,
        origin=origin,
        purpose=purpose,
    )
