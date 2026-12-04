"""Strict observation schema security regression."""

from datetime import (
    date,
    datetime,
    timedelta,
    timezone,
)

import pytest
from pydantic import ValidationError

from citymind.ingestion.observation_schema import (
    NormalizedAirQualityObservation as Observation,
)


@pytest.fixture
def valid_payload():
    return {
        "schema_version": 1,
        "city_id": "izmir",
        "country_code": "TR",
        "provider_id": "izmir_municipality",
        "source_type": "physical_measurement",
        "region_id": "6",
        "region_name": "Cigli",
        "station_id": None,
        "pollutant": "pm10",
        "value": 11.0,
        "unit": "µg/m³",
        "observation_date": date(2026, 12, 3),
        "measured_at": None,
        "retrieved_at": datetime(
            2026, 12, 4, 12, 0,
            tzinfo=timezone.utc,
        ),
        "averaging_period": "daily",
        "quality_status": "valid",
        "source_url": (
            "https://openapi.izmir.bel.tr"
            "/api/ibb/cevre/havadegerleri/2026-12-04"
        ),
        "eligible_for_live_alert": False,
    }


@pytest.mark.parametrize(
    "changes",
    [
        {"schema_version": True},
        {"schema_version": 1.0},
        {"schema_version": 2},
        {"eligible_for_live_alert": 0},
        {"eligible_for_live_alert": 0.0},
        {"eligible_for_live_alert": True},
        {"eligible_for_live_alert": "false"},
        {"value": True},
        {"value": "11.0"},
        {"value": -1.0},
        {"value": float("nan")},
        {"value": float("inf")},
        {"city_id": "unknown"},
        {"country_code": "AT"},
        {"pollutant": "unknown"},
        {"unit": "mg/m3"},
        {
            "retrieved_at": datetime(
                2026, 12, 4, 12, 0
            )
        },
        {"unexpected_field": "test"},
        {"source_url": "http://example.com/"},
        {"value": None},
        {"quality_status": "invalid"},
        {"region_id": ""},
        {"region_name": "x" * 201},
    ],
)
def test_invalid_observation_rejected(
    valid_payload, changes
):
    with pytest.raises(ValidationError):
        Observation(
            **{**valid_payload, **changes}
        )


def test_valid_observation(valid_payload):
    observation = Observation(**valid_payload)

    assert observation.schema_version == 1
    assert type(observation.schema_version) is int
    assert observation.value == 11.0
    assert observation.eligible_for_live_alert is False


def test_integer_measurement_accepted(valid_payload):
    valid_payload["value"] = 11

    observation = Observation(**valid_payload)

    assert observation.value == 11.0
    assert type(observation.value) is float


def test_zero_measurement_accepted(valid_payload):
    valid_payload["value"] = 0.0

    assert Observation(**valid_payload).value == 0.0


@pytest.mark.parametrize(
    "status",
    ["missing", "invalid", "quarantined"],
)
def test_nonvalid_observation_without_value(
    valid_payload, status
):
    valid_payload["quality_status"] = status
    valid_payload["value"] = None

    observation = Observation(**valid_payload)

    assert observation.quality_status == status
    assert observation.value is None
    assert observation.eligible_for_live_alert is False


def test_frozen_observation(valid_payload):
    observation = Observation(**valid_payload)

    with pytest.raises(ValidationError):
        observation.value = 99.0


def test_future_measurement_rejected(valid_payload):
    valid_payload["measured_at"] = (
        valid_payload["retrieved_at"]
        + timedelta(seconds=1)
    )

    with pytest.raises(ValidationError):
        Observation(**valid_payload)


def test_naive_measurement_rejected(valid_payload):
    valid_payload["measured_at"] = datetime(
        2026, 12, 3, 12, 0
    )

    with pytest.raises(ValidationError):
        Observation(**valid_payload)


def test_timestamp_normalized_to_utc(valid_payload):
    valid_payload["retrieved_at"] = datetime(
        2026, 12, 4, 15, 0,
        tzinfo=timezone(timedelta(hours=3)),
    )

    observation = Observation(**valid_payload)

    assert observation.retrieved_at == datetime(
        2026, 12, 4, 12, 0,
        tzinfo=timezone.utc,
    )
    assert observation.retrieved_at.tzinfo is timezone.utc


@pytest.mark.parametrize(
    "city,country",
    [
        ("izmir", "TR"),
        ("vienna", "AT"),
        ("barcelona", "ES"),
    ],
)
def test_supported_city_country_pairs(
    valid_payload, city, country
):
    valid_payload["city_id"] = city
    valid_payload["country_code"] = country

    observation = Observation(**valid_payload)

    assert observation.city_id == city
    assert observation.country_code == country
