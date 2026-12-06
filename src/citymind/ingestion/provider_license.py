"""Central fail-closed provider license policy.

Recorded license evidence is not operational authorization.
Only synthetic offline testing is currently permitted.

Data origin declarations must be established by trusted
callers. This module does not authenticate payload origin.
"""

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType

from citymind.ingestion.provider_interface import ProviderId

class LicenseStatus(str, Enum):
    DOCUMENTED = "documented"
    UNVERIFIED = "unverified"

class DataOrigin(str, Enum):
    SYNTHETIC_FIXTURE = "synthetic_fixture"
    REAL_PROVIDER = "real_provider"
    UNKNOWN = "unknown"

class DataUsagePurpose(str, Enum):
    OFFLINE_TEST = "offline_test"
    LIVE_VERIFICATION = "live_verification"
    HISTORICAL_ANALYSIS = "historical_analysis"
    PERSISTENT_STORAGE = "persistent_storage"
    PUBLIC_REDISTRIBUTION = "public_redistribution"
    COMMERCIAL_USE = "commercial_use"
    LIVE_ALERT = "live_alert"
    MODEL_TRAINING = "model_training"
    RAG_INDEXING = "rag_indexing"
    PUBLIC_DISPLAY = "public_display"

class LicensePolicyViolation(PermissionError):
    """Requested operation is not authorized."""

@dataclass(frozen=True, slots=True)
class AttributionMetadata:

    provider_id: ProviderId
    source_name: str
    attribution_text: str
    license_reference_url: str
    evidence_document: str

    @property
    def attribution_required(self) -> bool:
        return True

    @property
    def transformation_disclosure_required(self) -> bool:
        return True

@dataclass(frozen=True, slots=True)
class ProviderLicensePolicy:

    provider_id: ProviderId
    status: LicenseStatus
    license_identifier: str | None
    attribution: AttributionMetadata
    unresolved_requirements: tuple[str, ...]

    @property
    def runtime_license_approved(self) -> bool:
        return False

    @property
    def synthetic_offline_allowed(self) -> bool:
        return True

    @property
    def commercial_use_allowed(self) -> bool:
        return False

    @property
    def historical_use_allowed(self) -> bool:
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

_POLICIES = MappingProxyType({

    ProviderId.IZMIR: ProviderLicensePolicy(
        provider_id=ProviderId.IZMIR,
        status=LicenseStatus.DOCUMENTED,
        license_identifier="CC-BY-4.0",
        attribution=AttributionMetadata(
            provider_id=ProviderId.IZMIR,
            source_name="Izmir Metropolitan Municipality",
            attribution_text=(
                "Izmir Metropolitan Municipality, "
                "Air Quality Measurement Data."
            ),
            license_reference_url=(
                "https://creativecommons.org/licenses/by/4.0/"
            ),
            evidence_document=(
                "docs/izmir-provider-verification.md"
            ),
        ),
        unresolved_requirements=(
            "runtime_license_approval",
            "operation_specific_storage_approval",
            "operation_specific_redistribution_approval",
            "additional_applicable_terms_review",
        ),
    ),

    ProviderId.VIENNA: ProviderLicensePolicy(
        provider_id=ProviderId.VIENNA,
        status=LicenseStatus.UNVERIFIED,
        license_identifier=None,
        attribution=AttributionMetadata(
            provider_id=ProviderId.VIENNA,
            source_name="Stadt Wien",
            attribution_text=(
                "Datenquelle: Stadt Wien - data.wien.gv.at"
            ),
            license_reference_url=(
                "https://digitales.wien.gv.at/"
                "ogd-nutzungsbedingungen/"
            ),
            evidence_document=(
                "docs/vienna-live-readiness.md"
            ),
        ),
        unresolved_requirements=(
            "exact_csv_distribution_license",
            "dataset_specific_license_exceptions",
            "storage_rights",
            "redistribution_rights",
            "runtime_license_approval",
        ),
    ),

    ProviderId.BARCELONA: ProviderLicensePolicy(
        provider_id=ProviderId.BARCELONA,
        status=LicenseStatus.UNVERIFIED,
        license_identifier=None,
        attribution=AttributionMetadata(
            provider_id=ProviderId.BARCELONA,
            source_name="Generalitat de Catalunya",
            attribution_text=(
                "Generalitat de Catalunya - XVPCA, "
                "Dataset tasf-thgu."
            ),
            license_reference_url=(
                "https://web.gencat.cat/en/generalitat/"
                "dades-indicadors/dades-obertes/llicencies"
            ),
            evidence_document=(
                "docs/barcelona-provider-verification.md"
            ),
        ),
        unresolved_requirements=(
            "dataset_specific_license_exceptions",
            "source_update_date_disclosure",
            "storage_rights",
            "redistribution_rights",
            "runtime_license_approval",
        ),
    ),
})

def get_provider_license_policy(
    provider_id: ProviderId,
) -> ProviderLicensePolicy:

    if type(provider_id) is not ProviderId:
        raise TypeError("Invalid provider identity")

    return _POLICIES[provider_id]

def list_provider_license_policies() -> tuple[
    ProviderLicensePolicy, ...
]:

    return tuple(_POLICIES.values())

def get_provider_attribution(
    provider_id: ProviderId,
) -> AttributionMetadata:

    return get_provider_license_policy(
        provider_id
    ).attribution

def validate_attribution(
    provider_id: ProviderId,
    attribution: AttributionMetadata,
) -> None:
    """Validate against canonical recorded source metadata."""

    expected = get_provider_attribution(provider_id)

    if type(attribution) is not AttributionMetadata:
        raise TypeError("Invalid attribution metadata")

    if attribution.provider_id is not provider_id:
        raise LicensePolicyViolation(
            "Attribution provider mismatch"
        )

    for field_name in (
        "source_name",
        "attribution_text",
        "license_reference_url",
        "evidence_document",
    ):
        if type(getattr(attribution, field_name)) is not str:
            raise LicensePolicyViolation(
                "Invalid attribution field type"
            )

    if attribution != expected:
        raise LicensePolicyViolation(
            "Attribution metadata mismatch"
        )

def validate_data_usage(
    provider_id: ProviderId,
    *,
    origin: DataOrigin,
    purpose: DataUsagePurpose,
) -> None:
    """Authorize only declared synthetic offline testing.

    This is a policy decision, not proof that the input
    actually originated from a synthetic fixture.
    """

    policy = get_provider_license_policy(provider_id)

    if type(origin) is not DataOrigin:
        raise TypeError("Invalid data origin")

    if type(purpose) is not DataUsagePurpose:
        raise TypeError("Invalid data usage purpose")

    if (
        origin is DataOrigin.SYNTHETIC_FIXTURE
        and purpose is DataUsagePurpose.OFFLINE_TEST
        and policy.synthetic_offline_allowed
    ):
        return

    raise LicensePolicyViolation(
        f"Usage blocked: {provider_id.value}; "
        f"origin={origin.value}; "
        f"purpose={purpose.value}"
    )
