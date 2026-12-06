"""Offline provider calendar boundary tests."""

from datetime import date, datetime, timedelta, timezone

import pytest

from citymind.ingestion.provider_calendar import (
    get_provider_timezone,
    provider_local_date,
)

from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
)


@pytest.mark.parametrize(
    "provider,expected",
    [
        ("izmir_municipality", "Europe/Istanbul"),
        ("vienna_municipality", "Europe/Vienna"),
        ("catalonia_xvpca", "Europe/Madrid"),
    ],
)
def test_canonical_timezone(provider, expected):

    assert get_provider_timezone(provider).key == expected


@pytest.mark.parametrize(
    "provider,hour,minute,expected_day",
    [
        ("izmir_municipality", 20, 59, 6),
        ("izmir_municipality", 21, 0, 7),
        ("izmir_municipality", 23, 59, 7),
        ("vienna_municipality", 22, 59, 6),
        ("vienna_municipality", 23, 0, 7),
        ("catalonia_xvpca", 22, 59, 6),
        ("catalonia_xvpca", 23, 0, 7),
    ],
)
def test_winter_midnight_boundary(
    provider,
    hour,
    minute,
    expected_day,
):

    timestamp = datetime(
        2026, 12, 6, hour, minute,
        tzinfo=timezone.utc,
    )

    assert provider_local_date(
        provider,
        timestamp,
    ) == date(2026, 12, expected_day)


@pytest.mark.parametrize(
    "provider,hour,minute,expected_day",
    [
        ("izmir_municipality", 20, 59, 6),
        ("izmir_municipality", 21, 0, 7),
        ("vienna_municipality", 21, 59, 6),
        ("vienna_municipality", 22, 0, 7),
        ("catalonia_xvpca", 21, 59, 6),
        ("catalonia_xvpca", 22, 0, 7),
    ],
)
def test_summer_midnight_boundary(
    provider,
    hour,
    minute,
    expected_day,
):

    timestamp = datetime(
        2026, 7, 6, hour, minute,
        tzinfo=timezone.utc,
    )

    assert provider_local_date(
        provider,
        timestamp,
    ) == date(2026, 7, expected_day)


@pytest.mark.parametrize(
    "provider",
    ["unknown", "", "open_meteo", "IZMIR"],
)
def test_unknown_provider_rejected(provider):

    with pytest.raises(ValueError):
        get_provider_timezone(provider)


@pytest.mark.parametrize(
    "provider",
    [None, True, 1, {}, ProviderId.IZMIR],
)
def test_invalid_provider_type(provider):

    with pytest.raises(TypeError):
        get_provider_timezone(provider)


@pytest.mark.parametrize(
    "timestamp",
    [
        None,
        True,
        1,
        "2026-12-06",
        date(2026, 12, 6),
        datetime(2026, 12, 6),
    ],
)
def test_invalid_timestamp_rejected(timestamp):

    with pytest.raises(ValueError):

        provider_local_date(
            "izmir_municipality",
            timestamp,
        )


@pytest.mark.parametrize("provider", list(ProviderId))
def test_equivalent_instants(provider):

    utc = datetime(
        2026, 12, 6, 22, 30,
        tzinfo=timezone.utc,
    )

    offset = utc.astimezone(
        timezone(timedelta(hours=-5))
    )

    assert provider_local_date(
        provider.value,
        utc,
    ) == provider_local_date(
        provider.value,
        offset,
    )


@pytest.mark.parametrize(
    "provider,hour",
    [
        (ProviderId.IZMIR, 21),
        (ProviderId.BARCELONA, 23),
    ],
)
def test_local_today_request_accepted(provider, hour):

    now = datetime(
        2026, 12, 6, hour,
        tzinfo=timezone.utc,
    )

    request = ProviderRequest(
        provider_id=provider,
        retrieved_at=now,
        now=now,
        requested_date=date(2026, 12, 7),
    )

    assert request.requested_date == date(
        2026, 12, 7
    )

    assert request.now == now


@pytest.mark.parametrize(
    "provider,hour",
    [
        (ProviderId.IZMIR, 20),
        (ProviderId.BARCELONA, 22),
    ],
)
def test_future_local_date_rejected(provider, hour):

    now = datetime(
        2026, 12, 6, hour,
        tzinfo=timezone.utc,
    )

    with pytest.raises(ValueError):

        ProviderRequest(
            provider_id=provider,
            retrieved_at=now,
            now=now,
            requested_date=date(2026, 12, 7),
        )


@pytest.mark.parametrize(
    "provider",
    [ProviderId.IZMIR, ProviderId.BARCELONA],
)
def test_future_retrieval_remains_blocked(provider):

    now = datetime(
        2026, 12, 6, 23, 30,
        tzinfo=timezone.utc,
    )

    with pytest.raises(ValueError):

        ProviderRequest(
            provider_id=provider,
            retrieved_at=now + timedelta(seconds=1),
            now=now,
            requested_date=date(2026, 12, 7),
        )


def test_vienna_request_without_date():

    now = datetime(
        2026, 12, 6, 23, 30,
        tzinfo=timezone.utc,
    )

    request = ProviderRequest(
        provider_id=ProviderId.VIENNA,
        retrieved_at=now,
        now=now,
    )

    assert request.requested_date is None


@pytest.mark.parametrize(
    "provider",
    [
        "izmir_municipality",
        "vienna_municipality",
        "catalonia_xvpca",
    ],
)
def test_year_boundary(provider):

    timestamp = datetime(
        2026, 12, 31, 23, 30,
        tzinfo=timezone.utc,
    )

    assert provider_local_date(
        provider,
        timestamp,
    ) == date(2027, 1, 1)
