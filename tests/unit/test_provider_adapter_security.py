"""Cross-provider offline contract and security regression tests."""

from dataclasses import replace
from datetime import date, datetime, timezone
from itertools import permutations

import pytest

from citymind.ingestion.provider_adapters.izmir import (
    IzmirAdapter,
)
from citymind.ingestion.provider_adapters.vienna import (
    ViennaAdapter,
)
from citymind.ingestion.provider_adapters.barcelona import (
    BarcelonaAdapter,
)

from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
    SourceType,
)

from citymind.ingestion.provider_capability import (
    get_provider_capability,
    list_provider_capabilities,
    validate_result_capability,
)

from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
    LicensePolicyViolation,
    get_provider_attribution,
    get_provider_license_policy,
    list_provider_license_policies,
    validate_attribution,
    validate_data_usage,
)

from citymind.ingestion.provider_result import (
    ProviderQualitySummary,
    ProviderTemporalSummary,
    QualityUnit,
    UnifiedProviderResult,
)

from citymind.network.access import (
    require_provider_access,
)

from citymind.network.errors import (
    URLPolicyViolation,
)


NOW = datetime(
    2026, 12, 6, 12,
    tzinfo=timezone.utc,
)

DAY = date(2026, 12, 6)

PROVIDERS = tuple(ProviderId)

ADAPTERS = {
    ProviderId.IZMIR: IzmirAdapter,
    ProviderId.VIENNA: ViennaAdapter,
    ProviderId.BARCELONA: BarcelonaAdapter,
}

ATTRIBUTION_FIELDS = (
    "source_name",
    "attribution_text",
    "license_reference_url",
    "evidence_document",
)

RESTRICTIONS = (
    "network_authorized",
    "live_alert_allowed",
    "persistence_allowed",
    "redistribution_allowed",
    "historical_use_authorized",
)


def make_adapter(provider):

    return ADAPTERS[provider](
        origin=DataOrigin.SYNTHETIC_FIXTURE,
        purpose=DataUsagePurpose.OFFLINE_TEST,
    )


def make_request(provider):

    return ProviderRequest(
        provider_id=provider,
        requested_date=(
            None
            if provider is ProviderId.VIENNA
            else DAY
        ),
        retrieved_at=NOW,
        now=NOW,
    )


def empty_result(provider):

    capability = get_provider_capability(provider)

    return UnifiedProviderResult(
        request=make_request(provider),
        city_id=capability.city_id,
        source_type=capability.source_type,
        quality=ProviderQualitySummary(
            unit=capability.quality_unit,
            total=0,
            valid=0,
            missing=0,
            invalid=0,
            quarantined=0,
        ),
        temporal=(
            None
            if provider is ProviderId.IZMIR
            else ProviderTemporalSummary(total=0)
        ),
    )


class EqualitySpoof:
    """Object that attempts to bypass equality validation."""

    def __eq__(self, other):
        return True

    def __ne__(self, other):
        return False


class StringSubclass(str):
    pass


def test_catalog_provider_sets_identical():

    expected = set(PROVIDERS)

    assert set(ADAPTERS) == expected

    assert {
        item.provider_id
        for item in list_provider_capabilities()
    } == expected

    assert {
        item.provider_id
        for item in list_provider_license_policies()
    } == expected


@pytest.mark.parametrize("provider", PROVIDERS)
def test_adapter_catalog_identity_consistency(provider):

    adapter = make_adapter(provider)
    capability = get_provider_capability(provider)
    policy = get_provider_license_policy(provider)

    assert adapter.provider_id is provider
    assert capability.provider_id is provider
    assert policy.provider_id is provider

    assert adapter.source_type is capability.source_type
    assert policy.attribution.provider_id is provider

    validate_attribution(
        provider,
        policy.attribution,
    )


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("field", ATTRIBUTION_FIELDS)
def test_attribution_equality_spoof_blocked(provider, field):

    metadata = get_provider_attribution(provider)

    modified = replace(
        metadata,
        **{field: EqualitySpoof()},
    )

    with pytest.raises(
        LicensePolicyViolation,
        match="Invalid attribution field type",
    ):
        validate_attribution(provider, modified)


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("field", ATTRIBUTION_FIELDS)
def test_attribution_string_subclass_blocked(provider, field):

    metadata = get_provider_attribution(provider)

    modified = replace(
        metadata,
        **{
            field: StringSubclass(
                getattr(metadata, field)
            )
        },
    )

    with pytest.raises(
        LicensePolicyViolation,
        match="Invalid attribution field type",
    ):
        validate_attribution(provider, modified)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_canonical_attribution_copy_accepted(provider):

    metadata = get_provider_attribution(provider)

    validate_attribution(
        provider,
        replace(metadata),
    )


@pytest.mark.parametrize(
    "adapter_provider,request_provider",
    tuple(permutations(PROVIDERS, 2)),
)
def test_cross_provider_identity_matrix(
    adapter_provider,
    request_provider,
):

    adapter = make_adapter(adapter_provider)

    with pytest.raises(
        ValueError,
        match="Provider request mismatch",
    ):
        adapter.process_payload(
            None,
            request=make_request(request_provider),
        )


@pytest.mark.parametrize("provider", PROVIDERS)
def test_empty_result_capability_consistency(provider):

    result = empty_result(provider)

    validate_result_capability(result)

    assert result.quality.total == 0
    assert result.quality.valid_ratio is None

    assert result.normalized_observations == ()
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()

    assert result.provenance.remote_origin_verified is False
    assert result.provenance.license_verified is False


@pytest.mark.parametrize("provider", PROVIDERS)
def test_empty_observation_coverage(provider):

    result = empty_result(provider)

    assert result.observation_coverage_complete is (
        provider is ProviderId.IZMIR
    )


@pytest.mark.parametrize(
    "source",
    [
        SourceType.MODEL_ESTIMATE,
        SourceType.UNKNOWN,
    ],
)
def test_empty_izmir_source_coverage_guard(source):

    result = replace(
        empty_result(ProviderId.IZMIR),
        source_type=source,
    )

    assert result.observation_coverage_complete is False

    with pytest.raises(
        ValueError,
        match="Provider source type mismatch",
    ):
        validate_result_capability(result)


def test_empty_izmir_missing_date_coverage_guard():

    result = empty_result(ProviderId.IZMIR)

    modified = replace(
        result,
        request=replace(
            result.request,
            requested_date=None,
        ),
    )

    assert modified.observation_coverage_complete is False

    with pytest.raises(
        ValueError,
        match="Requested date required",
    ):
        validate_result_capability(modified)


def test_izmir_incomplete_coverage_guard():

    result = replace(
        empty_result(ProviderId.IZMIR),
        quality=ProviderQualitySummary(
            unit=QualityUnit.RECORD,
            total=1,
            valid=1,
            missing=0,
            invalid=0,
            quarantined=0,
        ),
    )

    assert result.observation_coverage_complete is False

    with pytest.raises(
        ValueError,
        match="Incomplete observation coverage",
    ):
        validate_result_capability(result)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_common_restrictions_consistent(provider):

    result = empty_result(provider)
    capability = get_provider_capability(provider)
    policy = get_provider_license_policy(provider)

    for field in RESTRICTIONS:

        assert getattr(result.restrictions, field) is False
        assert getattr(capability, field) is False

    assert policy.runtime_license_approved is False
    assert policy.historical_use_allowed is False
    assert policy.persistence_allowed is False
    assert policy.redistribution_allowed is False
    assert policy.live_alert_allowed is False


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize(
    "origin",
    [DataOrigin.REAL_PROVIDER, DataOrigin.UNKNOWN],
)
def test_real_or_unknown_origin_denied(provider, origin):

    with pytest.raises(LicensePolicyViolation):

        validate_data_usage(
            provider,
            origin=origin,
            purpose=DataUsagePurpose.OFFLINE_TEST,
        )


@pytest.mark.parametrize(
    "provider,unit",
    [
        (ProviderId.IZMIR, QualityUnit.RECORD),
        (ProviderId.VIENNA, QualityUnit.MEASUREMENT),
        (
            ProviderId.BARCELONA,
            QualityUnit.HOURLY_MEASUREMENT,
        ),
    ],
)
def test_quality_unit_preserved(provider, unit):

    result = empty_result(provider)

    assert result.quality.unit is unit


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("unit", tuple(QualityUnit))
def test_quality_unit_isolation(provider, unit):

    result = empty_result(provider)

    quality = replace(
        result.quality,
        unit=unit,
    )

    if unit is result.quality.unit:

        validate_result_capability(
            replace(result, quality=quality)
        )

    else:

        with pytest.raises(
            ValueError,
            match="Provider quality unit mismatch",
        ):
            replace(result, quality=quality)


def test_izmir_verified_temporal_promotion_guard():

    result = make_adapter(
        ProviderId.IZMIR
    ).process_payload(
        [
            {
                "OlcumTarihi": "2026-12-03T00:00:00",
                "BolgeId": 6,
                "BolgeAdi": "Synthetic Region",
                "OlcumDegeri": "11",
                "GazId": 1,
                "GazAdi": "PM10",
            }
        ],
        request=make_request(ProviderId.IZMIR),
    )

    assert result.quality.accepted == 1
    assert result.observation_coverage_complete is True

    modified = replace(
        result,
        temporal=ProviderTemporalSummary(
            total=1,
            verified=1,
        ),
    )

    with pytest.raises(
        ValueError,
        match="Temporal verification unsupported",
    ):
        validate_result_capability(modified)


@pytest.mark.parametrize(
    "provider",
    [ProviderId.VIENNA, ProviderId.BARCELONA],
)
def test_unverified_city_temporal_promotion_guard(provider):

    result = empty_result(provider)

    quality = replace(
        result.quality,
        total=1,
        valid=1,
    )

    with pytest.raises(
        ValueError,
        match="Temporal promotion is not authorized",
    ):
        replace(
            result,
            quality=quality,
            temporal=ProviderTemporalSummary(
                total=1,
                verified=1,
            ),
        )


def test_existing_izmir_network_policy_unchanged():

    require_provider_access(
        ProviderId.IZMIR.value
    )

    assert (
        get_provider_capability(
            ProviderId.IZMIR
        ).network_authorized
        is False
    )


@pytest.mark.parametrize(
    "provider",
    [ProviderId.VIENNA, ProviderId.BARCELONA],
)
def test_unapproved_city_network_policy(provider):

    with pytest.raises(URLPolicyViolation):

        require_provider_access(provider.value)

    assert (
        get_provider_capability(
            provider
        ).network_authorized
        is False
    )
