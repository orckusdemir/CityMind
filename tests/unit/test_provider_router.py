"""Offline provider router integration tests."""

import json

from dataclasses import FrozenInstanceError
from datetime import date, datetime, timezone

import pytest

from citymind.ingestion.provider_router import (
    ProviderRouter,
    ProviderRoutingError,
)

from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
    SourceType,
)

from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
    LicensePolicyViolation,
)

from citymind.ingestion.provider_result import (
    QualityUnit,
    QualityStatus,
    UnifiedProviderResult,
)

from citymind.ingestion.vienna_csv_parser import (
    COLUMN_COUNT,
    EXPECTED_COLUMNS,
    EXPECTED_PERIODS,
    EXPECTED_UNITS,
    POLLUTANT_COLUMNS,
)

from citymind.ingestion.barcelona_json_parser import (
    HOURLY_FIELDS,
)

NOW = datetime(
    2026, 12, 6, 12,
    tzinfo=timezone.utc,
)

DAY = date(2026, 12, 3)

PROVIDERS = tuple(ProviderId)

def make_router():

    return ProviderRouter(
        origin=DataOrigin.SYNTHETIC_FIXTURE,
        purpose=DataUsagePurpose.OFFLINE_TEST,
    )

def make_request(provider, **changes):

    return ProviderRequest(
        **{
            "provider_id": provider,
            "requested_date": (
                None
                if provider is ProviderId.VIENNA
                else DAY
            ),
            "retrieved_at": NOW,
            "now": NOW,
            **changes,
        }
    )

def izmir_payload(empty=False):

    if empty:
        return []

    return [{
        "OlcumTarihi": "2026-12-03T00:00:00",
        "BolgeId": 6,
        "BolgeAdi": "Synthetic Region",
        "OlcumDegeri": "11",
        "GazId": 1,
        "GazAdi": "PM10",
    }]

def vienna_payload(empty=False):

    headers = [
        "Lumes;v2.10;04.12.26-13:30:00",
        ";".join(EXPECTED_COLUMNS),
        ";".join(EXPECTED_PERIODS),
        ";".join(EXPECTED_UNITS),
    ]

    if not empty:

        row = [""] * COLUMN_COUNT
        row[0] = "TEST"

        for column in POLLUTANT_COLUMNS:
            row[column.timestamp_index] = (
                "04.12.2026, 13:30"
            )
            row[column.value_index] = "12,5"

        headers.append(";".join(row))

    return (
        "\n".join(headers) + "\n"
    ).encode("cp1252")

def barcelona_payload(empty=False):

    if empty:
        return b"[]"

    row = {
        "codi_ine": "08019",
        "codi_eoi": "TEST01",
        "nom_estacio": "Synthetic Station",
        "data": "2026-12-03T00:00:00.000",
        "contaminant": "NO2",
        "magnitud": "8",
        "unitats": "\u00b5g/m\u00b3",
    }

    row.update({
        field: "12.5"
        for field in HOURLY_FIELDS
    })

    return json.dumps(
        [row],
        ensure_ascii=False,
    ).encode("utf-8")

PAYLOADS = {
    ProviderId.IZMIR: izmir_payload,
    ProviderId.VIENNA: vienna_payload,
    ProviderId.BARCELONA: barcelona_payload,
}

def test_router_immutable():

    router = make_router()

    with pytest.raises(FrozenInstanceError):
        router.origin = DataOrigin.REAL_PROVIDER

def test_router_policy_arguments_required():

    with pytest.raises(TypeError):
        ProviderRouter()

@pytest.mark.parametrize(
    "origin",
    [DataOrigin.REAL_PROVIDER, DataOrigin.UNKNOWN],
)
def test_unapproved_origin_blocked(origin):

    with pytest.raises(LicensePolicyViolation):

        ProviderRouter(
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
def test_unapproved_purpose_blocked(purpose):

    with pytest.raises(LicensePolicyViolation):

        ProviderRouter(
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose=purpose,
        )

@pytest.mark.parametrize(
    "origin",
    [None, True, 1, "synthetic_fixture"],
)
def test_invalid_origin_blocked(origin):

    with pytest.raises(TypeError):

        ProviderRouter(
            origin=origin,
            purpose=DataUsagePurpose.OFFLINE_TEST,
        )

@pytest.mark.parametrize(
    "purpose",
    [None, True, 1, "offline_test"],
)
def test_invalid_purpose_blocked(purpose):

    with pytest.raises(TypeError):

        ProviderRouter(
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose=purpose,
        )

@pytest.mark.parametrize(
    "invalid_request",
    [None, {}, True, "izmir_municipality", 1],
)
def test_invalid_request_blocked(invalid_request):

    with pytest.raises(TypeError):

        make_router().process_payload(
            [],
            request=invalid_request,
        )

@pytest.mark.parametrize(
    "provider",
    [ProviderId.IZMIR, ProviderId.BARCELONA],
)
def test_required_date_enforced(provider):

    with pytest.raises(
        ProviderRoutingError,
        match="Requested date required",
    ):

        make_router().process_payload(
            None,
            request=make_request(
                provider,
                requested_date=None,
            ),
        )

def test_vienna_date_rejected():

    with pytest.raises(
        ProviderRoutingError,
        match="Requested date unsupported",
    ):

        make_router().process_payload(
            None,
            request=make_request(
                ProviderId.VIENNA,
                requested_date=DAY,
            ),
        )

@pytest.mark.parametrize(
    "provider,city,unit,total",
    [
        (
            ProviderId.IZMIR,
            "izmir",
            QualityUnit.RECORD,
            1,
        ),
        (
            ProviderId.VIENNA,
            "vienna",
            QualityUnit.MEASUREMENT,
            11,
        ),
        (
            ProviderId.BARCELONA,
            "barcelona",
            QualityUnit.HOURLY_MEASUREMENT,
            24,
        ),
    ],
)
def test_three_city_dispatch(
    provider,
    city,
    unit,
    total,
):

    request = make_request(provider)

    result = make_router().process_payload(
        PAYLOADS[provider](),
        request=request,
    )

    assert type(result) is UnifiedProviderResult
    assert result.request == request
    assert result.provider_id is provider
    assert result.city_id == city

    assert result.source_type is (
        SourceType.PHYSICAL_MEASUREMENT
    )

    assert result.quality.unit is unit
    assert result.quality.total == total
    assert result.quality.valid == total
    assert result.quality.status is QualityStatus.CLEAN

    assert result.live_alert_candidates == ()

@pytest.mark.parametrize("provider", PROVIDERS)
def test_empty_result_mapping(provider):

    result = make_router().process_payload(
        PAYLOADS[provider](empty=True),
        request=make_request(provider),
    )

    assert result.quality.total == 0
    assert result.quality.status is QualityStatus.EMPTY
    assert result.quality.valid_ratio is None
    assert result.normalized_observations == ()
    assert result.live_alert_candidates == ()

@pytest.mark.parametrize("provider", PROVIDERS)
def test_operational_permissions_closed(provider):

    result = make_router().process_payload(
        PAYLOADS[provider](),
        request=make_request(provider),
    )

    for field in (
        "network_authorized",
        "live_alert_allowed",
        "persistence_allowed",
        "redistribution_allowed",
        "historical_use_authorized",
    ):
        assert getattr(
            result.restrictions,
            field,
        ) is False

    assert result.provenance.remote_origin_verified is False
    assert result.provenance.license_verified is False

@pytest.mark.parametrize("provider", PROVIDERS)
def test_deterministic_dispatch(provider):

    router = make_router()
    request = make_request(provider)
    payload = PAYLOADS[provider]()

    first = router.process_payload(
        payload,
        request=request,
    )

    second = router.process_payload(
        payload,
        request=request,
    )

    assert first == second

def test_izmir_observation_preserved():

    result = make_router().process_payload(
        izmir_payload(),
        request=make_request(ProviderId.IZMIR),
    )

    assert len(result.observations) == 1
    assert result.observation_coverage_complete is True

    assert (
        result.observations[0].reporting_delay_days
        == 0
    )

    assert len(result.historical_candidates) == 1
    assert result.live_alert_candidates == ()

@pytest.mark.parametrize(
    "provider",
    [ProviderId.VIENNA, ProviderId.BARCELONA],
)
def test_unverified_observation_promotion_blocked(provider):

    result = make_router().process_payload(
        PAYLOADS[provider](),
        request=make_request(provider),
    )

    assert result.temporal.verified == 0
    assert result.temporal.unverified == result.quality.total

    assert result.observations == ()
    assert result.normalized_observations == ()
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()

def test_sequential_three_city_isolation():

    router = make_router()

    results = tuple(
        router.process_payload(
            PAYLOADS[provider](),
            request=make_request(provider),
        )
        for provider in PROVIDERS
    )

    assert tuple(
        result.provider_id
        for result in results
    ) == PROVIDERS

    assert len({
        result.city_id
        for result in results
    }) == 3

    assert len({
        result.quality.unit
        for result in results
    }) == 3
