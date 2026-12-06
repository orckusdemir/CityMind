"""Offline multi-pollutant integration tests."""

from dataclasses import FrozenInstanceError

import pytest

from citymind.ingestion.provider_interface import ProviderId
from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
    LicensePolicyViolation,
)
from citymind.ingestion.pollutant_analysis import (
    supported_pollutants,
    analyze_pollutants,
)

from test_provider_router import (
    make_router,
    make_request,
    PAYLOADS,
    izmir_payload,
)


def routed(provider, empty=False):
    return make_router().process_payload(
        PAYLOADS[provider](empty=empty),
        request=make_request(provider),
    )


def analyze(result):
    return analyze_pollutants(
        result,
        origin=DataOrigin.SYNTHETIC_FIXTURE,
        purpose=DataUsagePurpose.OFFLINE_TEST,
    )


@pytest.mark.parametrize(
    "city,expected",
    [
        ("izmir", {"pm10", "so2"}),
        (
            "vienna",
            {"pm25", "pm10", "no2", "nox",
             "o3", "so2", "co"},
        ),
        (
            "barcelona",
            {"pm25", "pm10", "no2", "no",
             "nox", "o3", "so2", "co"},
        ),
    ],
)
def test_supported_pollutants(city, expected):
    assert set(supported_pollutants(city)) == expected


def test_common_pollutants():
    common = (
        set(supported_pollutants("izmir"))
        & set(supported_pollutants("vienna"))
        & set(supported_pollutants("barcelona"))
    )

    assert common == {"pm10", "so2"}


def test_izmir_pollutant_summary():
    report = analyze(routed(ProviderId.IZMIR))

    assert report.observed_pollutants == ("pm10",)
    assert report.pollutants_without_observations == ("so2",)

    summary = report.summaries[0]

    assert summary.total == 1
    assert summary.valid == 1
    assert summary.minimum == 11.0
    assert summary.maximum == 11.0
    assert summary.arithmetic_mean == 11.0
    assert summary.unit == "µg/m³"
    assert summary.averaging_period == "daily"


def test_multiple_pollutants_not_pooled():
    payload = izmir_payload()

    second = dict(payload[0])
    second.update(
        GazId=2,
        GazAdi="SO2",
        OlcumDegeri="4",
    )

    payload.append(second)

    result = make_router().process_payload(
        payload,
        request=make_request(ProviderId.IZMIR),
    )

    report = analyze(result)

    summaries = {
        item.pollutant: item
        for item in report.summaries
    }

    assert report.observed_pollutants == ("pm10", "so2")
    assert summaries["pm10"].arithmetic_mean == 11.0
    assert summaries["so2"].arithmetic_mean == 4.0


def test_valid_measurements_aggregated():
    payload = izmir_payload()

    second = dict(payload[0])
    second.update(
        BolgeId=7,
        BolgeAdi="Synthetic Region",
        OlcumDegeri="21",
    )

    payload.append(second)

    result = make_router().process_payload(
        payload,
        request=make_request(ProviderId.IZMIR),
    )

    summary = analyze(result).summaries[0]

    assert summary.total == 2
    assert summary.valid == 2
    assert summary.minimum == 11.0
    assert summary.maximum == 21.0
    assert summary.arithmetic_mean == 16.0


def test_missing_value_not_replaced_with_zero():
    payload = izmir_payload()

    second = dict(payload[0])
    second.update(
        BolgeId=7,
        BolgeAdi="Synthetic Region",
        OlcumDegeri=None,
    )

    payload.append(second)

    result = make_router().process_payload(
        payload,
        request=make_request(ProviderId.IZMIR),
    )

    summary = analyze(result).summaries[0]

    assert summary.total == 2
    assert summary.valid == 1
    assert summary.missing == 1
    assert summary.arithmetic_mean == 11.0


def test_no_valid_values():
    payload = izmir_payload()
    payload[0]["OlcumDegeri"] = None

    result = make_router().process_payload(
        payload,
        request=make_request(ProviderId.IZMIR),
    )

    summary = analyze(result).summaries[0]

    assert summary.valid == 0
    assert summary.minimum is None
    assert summary.maximum is None
    assert summary.arithmetic_mean is None


def test_different_dates_not_pooled():
    payload = izmir_payload()

    second = dict(payload[0])
    second.update(
        OlcumTarihi="2026-12-02T00:00:00",
        OlcumDegeri="21",
    )

    payload.append(second)

    result = make_router().process_payload(
        payload,
        request=make_request(ProviderId.IZMIR),
    )

    report = analyze(result)

    assert len(report.summaries) == 2

    assert {
        item.arithmetic_mean
        for item in report.summaries
    } == {11.0, 21.0}


@pytest.mark.parametrize(
    "provider",
    [ProviderId.VIENNA, ProviderId.BARCELONA],
)
def test_unverified_data_not_promoted(provider):
    report = analyze(routed(provider))

    assert report.summaries == ()
    assert report.observed_pollutants == ()
    assert report.observation_coverage_complete is False
    assert report.supported_pollutants


@pytest.mark.parametrize("provider", tuple(ProviderId))
def test_empty_result(provider):
    report = analyze(routed(provider, empty=True))

    assert report.summaries == ()
    assert report.observed_pollutants == ()


@pytest.mark.parametrize("provider", tuple(ProviderId))
def test_operational_permissions_blocked(provider):
    report = analyze(routed(provider))

    for name in (
        "cross_city_comparison_authorized",
        "operational_use_authorized",
        "live_alert_allowed",
        "persistence_allowed",
        "redistribution_allowed",
        "historical_use_authorized",
    ):
        assert getattr(report, name) is False


@pytest.mark.parametrize(
    "origin",
    [DataOrigin.REAL_PROVIDER, DataOrigin.UNKNOWN],
)
def test_unapproved_origin_blocked(origin):
    with pytest.raises(LicensePolicyViolation):
        analyze_pollutants(
            routed(ProviderId.IZMIR),
            origin=origin,
            purpose=DataUsagePurpose.OFFLINE_TEST,
        )


@pytest.mark.parametrize(
    "purpose",
    [
        purpose for purpose in DataUsagePurpose
        if purpose is not DataUsagePurpose.OFFLINE_TEST
    ],
)
def test_unapproved_purpose_blocked(purpose):
    with pytest.raises(LicensePolicyViolation):
        analyze_pollutants(
            routed(ProviderId.IZMIR),
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose=purpose,
        )


@pytest.mark.parametrize(
    "city",
    ["istanbul", "", "IZMIR", "../izmir"],
)
def test_unknown_city_rejected(city):
    with pytest.raises(ValueError):
        supported_pollutants(city)


def test_duplicate_identity_rejected():
    result = routed(ProviderId.IZMIR)

    object.__setattr__(
        result,
        "observations",
        result.observations * 2,
    )

    with pytest.raises(ValueError):
        analyze(result)


def test_report_immutable():
    report = analyze(routed(ProviderId.IZMIR))

    with pytest.raises(FrozenInstanceError):
        report.city_id = "vienna"


def test_deterministic_analysis():
    result = routed(ProviderId.IZMIR)

    assert analyze(result) == analyze(result)


def test_truncation_preserved():
    from dataclasses import replace

    result = replace(
        routed(ProviderId.BARCELONA),
        possible_truncation=True,
    )

    report = analyze(result)

    assert report.possible_truncation is True
    assert report.summaries == ()
