"""Unified provider assessment integration and security."""

from dataclasses import FrozenInstanceError

import pytest

from citymind.ingestion.provider_interface import ProviderId
from citymind.ingestion.provider_assessment import (
    assess_provider_result,
)
from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
    LicensePolicyViolation,
)
from citymind.ingestion.provider_result import QualityStatus
from citymind.ingestion.provider_freshness import (
    ProviderFreshnessStatus,
)

from test_provider_router import (
    make_router,
    make_request,
    PAYLOADS,
)


PROVIDERS = tuple(ProviderId)


def routed(provider, empty=False):
    return make_router().process_payload(
        PAYLOADS[provider](empty=empty),
        request=make_request(provider),
    )


def assess(result):
    return assess_provider_result(
        result,
        origin=DataOrigin.SYNTHETIC_FIXTURE,
        purpose=DataUsagePurpose.OFFLINE_TEST,
    )


@pytest.mark.parametrize("provider", PROVIDERS)
def test_common_assessment(provider):
    result = routed(provider)
    report = assess(result)

    assert report.provider_id is provider
    assert report.city_id == result.city_id
    assert report.schema_version == 1

    assert report.quality.quality == result.quality
    assert report.quality.numeric_status is QualityStatus.CLEAN
    assert report.freshness.status is ProviderFreshnessStatus.UNKNOWN

    assert report.capability.provider_id is provider
    assert report.attribution.provider_id is provider

    assert report.result is not result
    assert report.result == report.freshness.result


@pytest.mark.parametrize("provider", PROVIDERS)
def test_empty_assessment(provider):
    report = assess(routed(provider, empty=True))

    assert report.quality.numeric_status is QualityStatus.EMPTY
    assert report.freshness.status is ProviderFreshnessStatus.EMPTY
    assert report.quality.valid_input_ratio is None
    assert report.has_quality_issues is True


@pytest.mark.parametrize("provider", PROVIDERS)
def test_all_operational_permissions_blocked(provider):
    report = assess(routed(provider))

    for name in (
        "remote_origin_verified",
        "license_verified",
        "operational_use_authorized",
        "network_authorized",
        "historical_use_authorized",
        "persistence_allowed",
        "redistribution_allowed",
        "live_alert_allowed",
    ):
        assert getattr(report, name) is False

    assert report.result.live_alert_candidates == ()
    assert report.freshness.freshness_verified is False


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize(
    "origin",
    [DataOrigin.REAL_PROVIDER, DataOrigin.UNKNOWN],
)
def test_unapproved_origins_blocked(provider, origin):
    with pytest.raises(LicensePolicyViolation):
        assess_provider_result(
            routed(provider),
            origin=origin,
            purpose=DataUsagePurpose.OFFLINE_TEST,
        )


@pytest.mark.parametrize(
    "purpose",
    [
        purpose
        for purpose in DataUsagePurpose
        if purpose is not DataUsagePurpose.OFFLINE_TEST
    ],
)
def test_unapproved_purposes_blocked(purpose):
    with pytest.raises(LicensePolicyViolation):
        assess_provider_result(
            routed(ProviderId.IZMIR),
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose=purpose,
        )


@pytest.mark.parametrize("provider", PROVIDERS)
def test_deterministic_assessment(provider):
    result = routed(provider)

    assert assess(result) == assess(result)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_quality_accounting_preserved(provider):
    result = routed(provider)
    report = assess(result)

    assert report.quality.unit is result.quality.unit
    assert report.quality.quality.total == result.quality.total
    assert report.quality.quality.valid == result.quality.valid


def test_izmir_calendar_delay_not_exact_age():
    report = assess(routed(ProviderId.IZMIR))

    assert report.freshness.date_only_valid_count == 1
    assert report.freshness.maximum_reporting_delay_days == 0
    assert report.freshness.exact_measurement_age_seconds is None


@pytest.mark.parametrize(
    "provider",
    [ProviderId.VIENNA, ProviderId.BARCELONA],
)
def test_unverified_temporal_data_not_promoted(provider):
    report = assess(routed(provider))

    assert report.result.normalized_observations == ()
    assert report.result.historical_candidates == ()
    assert report.freshness.exact_measurement_time_verified is False
    assert report.freshness.maximum_reporting_delay_days is None


def test_assessment_is_immutable():
    report = assess(routed(ProviderId.IZMIR))

    with pytest.raises(FrozenInstanceError):
        report.origin = DataOrigin.REAL_PROVIDER


@pytest.mark.parametrize("value", [None, {}, [], "invalid"])
def test_invalid_result_rejected(value):
    with pytest.raises(TypeError):
        assess(value)


def test_tampered_quality_rejected():
    result = routed(ProviderId.IZMIR)

    object.__setattr__(
        result.quality,
        "total",
        result.quality.total + 1,
    )

    with pytest.raises(ValueError):
        assess(result)


def test_tampered_observation_rejected():
    result = routed(ProviderId.IZMIR)

    object.__setattr__(
        result,
        "observations",
        (object(),),
    )

    with pytest.raises(TypeError):
        assess(result)


def test_tampered_temporal_rejected():
    result = routed(ProviderId.VIENNA)

    object.__setattr__(result, "temporal", object())

    with pytest.raises(TypeError):
        assess(result)


def test_tampered_restrictions_rejected():
    result = routed(ProviderId.BARCELONA)

    object.__setattr__(result, "restrictions", {})

    with pytest.raises(TypeError):
        assess(result)


def test_incomplete_observations_rejected():
    result = routed(ProviderId.IZMIR)

    object.__setattr__(result, "observations", ())

    with pytest.raises(ValueError):
        assess(result)


def test_degraded_quality_remains_independent_of_freshness():
    from test_provider_router import izmir_payload

    payload = izmir_payload()
    missing = dict(payload[0])
    missing["BolgeId"] = 7
    missing["OlcumDegeri"] = None
    payload.append(missing)

    result = make_router().process_payload(
        payload,
        request=make_request(ProviderId.IZMIR),
    )

    report = assess(result)

    assert report.quality.numeric_status is QualityStatus.DEGRADED
    assert report.has_quality_issues is True
    assert report.freshness.status is ProviderFreshnessStatus.UNKNOWN
    assert report.operational_use_authorized is False


def test_izmir_three_day_reporting_delay():
    from datetime import date
    from test_provider_router import izmir_payload

    result = make_router().process_payload(
        izmir_payload(),
        request=make_request(
            ProviderId.IZMIR,
            requested_date=date(2026, 12, 6),
        ),
    )

    report = assess(result)

    assert report.freshness.maximum_reporting_delay_days == 3
    assert report.freshness.exact_measurement_age_seconds is None
    assert report.live_alert_allowed is False


def test_truncation_does_not_authorize_use():
    from dataclasses import replace
    from citymind.ingestion.provider_quality import QualityIssue

    result = replace(
        routed(ProviderId.BARCELONA),
        possible_truncation=True,
    )

    report = assess(result)

    assert report.possible_truncation is True
    assert QualityIssue.POSSIBLE_TRUNCATION in report.quality.issues
    assert report.quality.dataset_completeness_verified is False
    assert report.operational_use_authorized is False


@pytest.mark.parametrize("provider", PROVIDERS)
def test_string_origin_cannot_bypass_policy(provider):
    with pytest.raises(TypeError):
        assess_provider_result(
            routed(provider),
            origin="synthetic_fixture",
            purpose=DataUsagePurpose.OFFLINE_TEST,
        )


@pytest.mark.parametrize("provider", PROVIDERS)
def test_string_purpose_cannot_bypass_policy(provider):
    with pytest.raises(TypeError):
        assess_provider_result(
            routed(provider),
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose="offline_test",
        )


@pytest.mark.parametrize("provider", PROVIDERS)
def test_assessment_does_not_modify_input(provider):
    result = routed(provider)
    original = repr(result)

    assess(result)

    assert repr(result) == original
