"""Offline security tests for provider license policies."""

from dataclasses import FrozenInstanceError, replace

import pytest

from citymind.ingestion.provider_interface import ProviderId

from citymind.ingestion.provider_license import (
    AttributionMetadata,
    DataOrigin,
    DataUsagePurpose,
    LicensePolicyViolation,
    LicenseStatus,
    get_provider_attribution,
    get_provider_license_policy,
    list_provider_license_policies,
    validate_attribution,
    validate_data_usage,
)

def test_catalog_contains_all_providers():

    policies = list_provider_license_policies()

    assert type(policies) is tuple
    assert len(policies) == 3

    assert {
        policy.provider_id for policy in policies
    } == set(ProviderId)

def test_izmir_documented_license():

    policy = get_provider_license_policy(
        ProviderId.IZMIR
    )

    assert policy.status is LicenseStatus.DOCUMENTED
    assert policy.license_identifier == "CC-BY-4.0"
    assert policy.runtime_license_approved is False

@pytest.mark.parametrize(
    "provider",
    [ProviderId.VIENNA, ProviderId.BARCELONA],
)
def test_unverified_dataset_license(provider):

    policy = get_provider_license_policy(provider)

    assert policy.status is LicenseStatus.UNVERIFIED
    assert policy.license_identifier is None
    assert policy.runtime_license_approved is False
    assert policy.unresolved_requirements

@pytest.mark.parametrize("provider", list(ProviderId))
def test_policy_immutable(provider):

    policy = get_provider_license_policy(provider)

    with pytest.raises(FrozenInstanceError):
        policy.status = LicenseStatus.DOCUMENTED

@pytest.mark.parametrize("provider", list(ProviderId))
def test_attribution_immutable(provider):

    attribution = get_provider_attribution(provider)

    with pytest.raises(FrozenInstanceError):
        attribution.source_name = "Unknown source"

@pytest.mark.parametrize("provider", list(ProviderId))
def test_operational_permissions_closed(provider):

    policy = get_provider_license_policy(provider)

    for name in (
        "runtime_license_approved",
        "commercial_use_allowed",
        "historical_use_allowed",
        "persistence_allowed",
        "redistribution_allowed",
        "live_alert_allowed",
    ):

        assert getattr(policy, name) is False

    assert policy.synthetic_offline_allowed is True

@pytest.mark.parametrize(
    "provider,source",
    [
        (
            ProviderId.IZMIR,
            "Izmir Metropolitan Municipality",
        ),
        (
            ProviderId.VIENNA,
            "Stadt Wien",
        ),
        (
            ProviderId.BARCELONA,
            "Generalitat de Catalunya",
        ),
    ],
)
def test_canonical_attribution(provider, source):

    attribution = get_provider_attribution(provider)

    assert attribution.provider_id is provider
    assert attribution.source_name == source
    assert attribution.attribution_required is True
    assert (
        attribution.transformation_disclosure_required
        is True
    )
    assert attribution.license_reference_url.startswith(
        "https://"
    )
    assert attribution.evidence_document.startswith(
        "docs/"
    )

    assert validate_attribution(
        provider,
        attribution,
    ) is None

def test_izmir_license_reference():

    attribution = get_provider_attribution(
        ProviderId.IZMIR
    )

    assert attribution.license_reference_url == (
        "https://creativecommons.org/licenses/by/4.0/"
    )

def test_vienna_attribution_text():

    attribution = get_provider_attribution(
        ProviderId.VIENNA
    )

    assert attribution.attribution_text == (
        "Datenquelle: Stadt Wien - data.wien.gv.at"
    )

def test_barcelona_dataset_attribution():

    attribution = get_provider_attribution(
        ProviderId.BARCELONA
    )

    assert "tasf-thgu" in attribution.attribution_text
    assert "XVPCA" in attribution.attribution_text

@pytest.mark.parametrize("provider", list(ProviderId))
@pytest.mark.parametrize("origin", list(DataOrigin))
@pytest.mark.parametrize("purpose", list(DataUsagePurpose))
def test_complete_usage_policy_matrix(
    provider,
    origin,
    purpose,
):

    allowed = (
        origin is DataOrigin.SYNTHETIC_FIXTURE
        and purpose is DataUsagePurpose.OFFLINE_TEST
    )

    if allowed:

        assert validate_data_usage(
            provider,
            origin=origin,
            purpose=purpose,
        ) is None

    else:

        with pytest.raises(LicensePolicyViolation):

            validate_data_usage(
                provider,
                origin=origin,
                purpose=purpose,
            )

@pytest.mark.parametrize(
    "value",
    [
        "izmir_municipality",
        "vienna_municipality",
        "catalonia_xvpca",
        "open_meteo",
        "unknown",
        "",
        None,
        True,
        1,
    ],
)
def test_invalid_provider_identity(value):

    with pytest.raises(TypeError):
        get_provider_license_policy(value)

@pytest.mark.parametrize(
    "value",
    [
        "synthetic_fixture",
        "real_provider",
        "",
        None,
        True,
        1,
    ],
)
def test_invalid_origin(value):

    with pytest.raises(TypeError):

        validate_data_usage(
            ProviderId.IZMIR,
            origin=value,
            purpose=DataUsagePurpose.OFFLINE_TEST,
        )

@pytest.mark.parametrize(
    "value",
    [
        "offline_test",
        "historical_analysis",
        "",
        None,
        True,
        1,
    ],
)
def test_invalid_purpose(value):

    with pytest.raises(TypeError):

        validate_data_usage(
            ProviderId.IZMIR,
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose=value,
        )

@pytest.mark.parametrize(
    "value",
    [None, {}, [], True, "attribution"],
)
def test_invalid_attribution_type(value):

    with pytest.raises(TypeError):

        validate_attribution(
            ProviderId.IZMIR,
            value,
        )

@pytest.mark.parametrize(
    "provider",
    [ProviderId.VIENNA, ProviderId.BARCELONA],
)
def test_cross_provider_attribution_rejected(provider):

    attribution = get_provider_attribution(provider)

    with pytest.raises(LicensePolicyViolation):

        validate_attribution(
            ProviderId.IZMIR,
            attribution,
        )

@pytest.mark.parametrize(
    "field,value",
    [
        ("source_name", "Unknown source"),
        ("attribution_text", ""),
        ("attribution_text", "Modified attribution"),
        ("license_reference_url", "https://example.com"),
        ("license_reference_url", "http://example.com"),
        ("evidence_document", "docs/fake-license.md"),
        ("provider_id", "izmir_municipality"),
    ],
)
def test_modified_attribution_rejected(field, value):

    original = get_provider_attribution(
        ProviderId.IZMIR
    )

    modified = replace(
        original,
        **{field: value},
    )

    with pytest.raises(LicensePolicyViolation):

        validate_attribution(
            ProviderId.IZMIR,
            modified,
        )

def test_forged_policy_does_not_modify_catalog():

    original = get_provider_license_policy(
        ProviderId.VIENNA
    )

    modified = replace(
        original,
        status=LicenseStatus.DOCUMENTED,
        license_identifier="CC-BY-4.0",
        unresolved_requirements=(),
    )

    assert modified.status is LicenseStatus.DOCUMENTED
    assert modified.runtime_license_approved is False

    canonical = get_provider_license_policy(
        ProviderId.VIENNA
    )

    assert canonical.status is LicenseStatus.UNVERIFIED
    assert canonical.license_identifier is None
    assert canonical.unresolved_requirements

def test_license_violation_is_permission_error():

    assert issubclass(
        LicensePolicyViolation,
        PermissionError,
    )

def test_caller_cannot_supply_policy_override():

    with pytest.raises(TypeError):

        validate_data_usage(
            ProviderId.IZMIR,
            origin=DataOrigin.REAL_PROVIDER,
            purpose=DataUsagePurpose.PERSISTENT_STORAGE,
            policy=get_provider_license_policy(
                ProviderId.IZMIR
            ),
        )

def test_caller_cannot_enable_runtime_approval():

    policy = get_provider_license_policy(
        ProviderId.IZMIR
    )

    with pytest.raises(TypeError):

        replace(
            policy,
            runtime_license_approved=True,
        )
