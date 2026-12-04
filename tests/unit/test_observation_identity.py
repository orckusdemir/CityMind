from datetime import date, datetime, timedelta, timezone

import pytest

from citymind.ingestion.observation_schema import (
    NormalizedAirQualityObservation,
)

from citymind.ingestion.observation_identity import (
    observation_identity,
)

@pytest.fixture
def sample():
    return {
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
        "retrieved_at": datetime(
            2026, 12, 4, 14, 0,
            tzinfo=timezone.utc,
        ),
        "averaging_period": "daily",
        "quality_status": "valid",
        "source_url": (
            "https://openapi.izmir.bel.tr"
            "/api/ibb/cevre/havadegerleri/2026-12-04"
        ),
    }

def make_observation(sample, **changes):
    return NormalizedAirQualityObservation(
        **{**sample, **changes}
    )

def test_deterministic_identity(sample):
    first = make_observation(sample)
    second = make_observation(sample)

    assert observation_identity(first) == (
        observation_identity(second)
    )

def test_identity_format(sample):
    identity = observation_identity(
        make_observation(sample)
    )

    assert identity.startswith("obs-v1-")
    assert len(identity) == 71
    assert len(bytes.fromhex(identity[7:])) == 32

@pytest.mark.parametrize(
    "changes",
    [
        {"region_id": "7"},
        {"station_id": "station-1"},
        {"pollutant": "so2"},
        {"observation_date": date(2026, 12, 2)},
        {"provider_id": "another_provider"},
        {"source_type": "model_estimate"},
        {
            "city_id": "vienna",
            "country_code": "AT",
        },
        {
            "city_id": "barcelona",
            "country_code": "ES",
        },
    ],
)
def test_distinct_observation_identity(
    sample, changes
):
    original = make_observation(sample)
    changed = make_observation(sample, **changes)

    assert observation_identity(original) != (
        observation_identity(changed)
    )

@pytest.mark.parametrize(
    "changes",
    [
        {"value": 25.0},
        {"region_name": "Updated region"},
        {
            "value": None,
            "quality_status": "missing",
        },
        {
            "source_url": (
                "https://openapi.izmir.bel.tr"
                "/api/ibb/cevre/havadegerleri/2026-12-03"
            ),
        },
    ],
)
def test_metadata_does_not_change_identity(
    sample, changes
):
    original = make_observation(sample)
    changed = make_observation(sample, **changes)

    assert observation_identity(original) == (
        observation_identity(changed)
    )

def test_retrieval_time_independence(sample):
    original = make_observation(sample)

    changed = make_observation(
        sample,
        retrieved_at=(
            sample["retrieved_at"]
            + timedelta(hours=2)
        ),
    )

    assert observation_identity(original) == (
        observation_identity(changed)
    )

def test_invalid_input():
    with pytest.raises(TypeError):
        observation_identity({})

def test_hourly_identity_requires_timestamp(sample):
    observation = make_observation(
        sample,
        averaging_period="1h",
    )

    with pytest.raises(ValueError):
        observation_identity(observation)

def test_distinct_hourly_observations(sample):
    first = make_observation(
        sample,
        averaging_period="1h",
        measured_at=datetime(
            2026, 12, 3, 10,
            tzinfo=timezone.utc,
        ),
    )

    second = make_observation(
        sample,
        averaging_period="1h",
        measured_at=datetime(
            2026, 12, 3, 11,
            tzinfo=timezone.utc,
        ),
    )

    assert observation_identity(first) != (
        observation_identity(second)
    )

def test_distinct_averaging_periods(sample):
    timestamp = datetime(
        2026, 12, 3, 10,
        tzinfo=timezone.utc,
    )

    first = make_observation(
        sample,
        averaging_period="1h",
        measured_at=timestamp,
    )

    second = make_observation(
        sample,
        averaging_period="24h",
        measured_at=timestamp,
    )

    assert observation_identity(first) != (
        observation_identity(second)
    )
