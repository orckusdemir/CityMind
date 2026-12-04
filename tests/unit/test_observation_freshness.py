from datetime import date, datetime, timedelta, timezone

import pytest

from citymind.ingestion.observation_schema import (
    NormalizedAirQualityObservation,
)

from citymind.ingestion.observation_freshness import (
    assess_observation_freshness,
)


NOW = datetime(
    2026, 12, 4, 14,
    tzinfo=timezone.utc,
)


def observation(**changes):

    data = {
        "city_id": "izmir",
        "country_code": "TR",
        "provider_id": "izmir_municipality",
        "source_type": "physical_measurement",
        "region_id": "6",
        "region_name": "Çiğli",
        "station_id": None,
        "pollutant": "pm10",
        "value": 11.0,
        "observation_date": date(2026, 12, 3),
        "measured_at": None,
        "retrieved_at": NOW,
        "averaging_period": "daily",
        "quality_status": "valid",
        "source_url": (
            "https://openapi.izmir.bel.tr"
            "/api/ibb/cevre/havadegerleri/2026-12-04"
        ),
    }

    return NormalizedAirQualityObservation(
        **{**data, **changes}
    )


def assess(**changes):

    return assess_observation_freshness(
        observation(**changes),
        now=NOW,
    )


def test_daily_observation_unknown_freshness():

    result = assess()

    assert result.status == "unknown"
    assert result.age_seconds is None
    assert result.eligible_for_historical_analysis
    assert result.eligible_for_live_alert is False


def test_same_day_unknown_measurement():

    result = assess(
        observation_date=NOW.date(),
    )

    assert result.status == "unknown"
    assert not result.eligible_for_historical_analysis
    assert result.eligible_for_live_alert is False


def test_future_observation_date():

    result = assess(
        observation_date=date(2026, 12, 5),
    )

    assert result.status == "future"
    assert not result.eligible_for_historical_analysis
    assert result.eligible_for_live_alert is False


@pytest.mark.parametrize(
    "status",
    ["missing", "invalid", "quarantined"],
)
def test_nonvalid_observation(status):

    result = assess(
        value=None,
        quality_status=status,
    )

    assert result.status == "unusable"
    assert not result.eligible_for_historical_analysis
    assert result.eligible_for_live_alert is False


@pytest.mark.parametrize(
    "seconds,expected",
    [
        (0, "fresh"),
        (3600, "fresh"),
        (43200, "fresh"),
        (86399, "fresh"),
        (86400, "fresh"),
        (86401, "stale"),
        (172800, "stale"),
    ],
)
def test_measurement_age(seconds, expected):

    measured_at = NOW - timedelta(
        seconds=seconds
    )

    result = assess(
        measured_at=measured_at,
        observation_date=measured_at.date(),
        averaging_period="1h",
    )

    assert result.status == expected
    assert result.age_seconds == seconds
    assert result.eligible_for_historical_analysis
    assert result.eligible_for_live_alert is False


def test_future_retrieval_timestamp():

    result = assess(
        retrieved_at=NOW + timedelta(hours=1),
    )

    assert result.status == "future"
    assert not result.eligible_for_historical_analysis
    assert result.eligible_for_live_alert is False


def test_future_measurement_and_retrieval():

    future = NOW + timedelta(hours=1)

    result = assess(
        measured_at=future,
        retrieved_at=future,
        observation_date=future.date(),
        averaging_period="1h",
    )

    assert result.status == "future"
    assert not result.eligible_for_historical_analysis
    assert result.eligible_for_live_alert is False


def test_timezone_normalization():

    measured_at = NOW - timedelta(hours=1)

    local_now = NOW.astimezone(
        timezone(timedelta(hours=3))
    )

    result = assess_observation_freshness(
        observation(
            measured_at=measured_at,
            observation_date=measured_at.date(),
            averaging_period="1h",
        ),
        now=local_now,
    )

    assert result.status == "fresh"
    assert result.age_seconds == 3600


@pytest.mark.parametrize(
    "invalid_now",
    [
        None,
        "2026-12-04",
        datetime(2026, 12, 4),
        date(2026, 12, 4),
    ],
)
def test_invalid_assessment_time(invalid_now):

    with pytest.raises(ValueError):
        assess_observation_freshness(
            observation(),
            now=invalid_now,
        )


def test_invalid_observation_type():

    with pytest.raises(TypeError):
        assess_observation_freshness(
            {},
            now=NOW,
        )


def test_deterministic_assessment():

    assert assess() == assess()
