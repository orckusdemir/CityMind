"""Observation provenance and identity security."""

from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from citymind.ingestion.izmir_normalizer import (
    normalize_observation,
)
from citymind.ingestion.observation_schema import (
    NormalizedAirQualityObservation as Observation,
)
from citymind.ingestion.observation_identity import (
    observation_identity,
)
from citymind.ingestion.observation_comparison import (
    compare_observations,
)
from citymind.ingestion.izmir_pipeline import (
    process_izmir_payload,
)

REQUESTED_DATE = date(2026, 12, 4)

RETRIEVED_AT = datetime(
    2026, 12, 4, 12, 0,
    tzinfo=timezone.utc,
)

BASE_URL = (
    "https://openapi.izmir.bel.tr"
    "/api/ibb/cevre/havadegerleri/"
)

@pytest.fixture
def record():
    return {
        "OlcumTarihi": "2026-12-03T00:00:00",
        "BolgeId": 6,
        "BolgeAdi": "Çiğli",
        "GazId": 1,
        "GazAdi": "PM10",
        "OlcumDegeri": "11",
    }

@pytest.fixture
def observation(record):
    return normalize_observation(
        record,
        requested_date=REQUESTED_DATE,
        retrieved_at=RETRIEVED_AT,
    )

def test_requested_date_preserved(observation):
    assert observation.requested_date == REQUESTED_DATE
    assert observation.observation_date == date(2026, 12, 3)

def test_source_url_matches_request(observation):
    assert observation.source_url == (
        BASE_URL + REQUESTED_DATE.isoformat()
    )

def test_unknown_measurement_time_preserved(observation):
    assert observation.measured_at is None
    assert observation.station_id is None
    assert observation.eligible_for_live_alert is False

@pytest.mark.parametrize(
    "changes",
    [
        {"source_url": "https://example.com/"},
        {"source_url": BASE_URL + "2026-12-03"},
        {"source_url": BASE_URL + "2026-12-04?x=1"},
        {"requested_date": date(2026, 12, 2)},
        {"observation_date": date(2026, 12, 5)},
        {"city_id": "vienna", "country_code": "AT"},
        {"source_type": "model_estimate"},
        {"station_id": "invented-station"},
        {"averaging_period": "1h"},
        {"pollutant": "pm25"},
    ],
)
def test_invalid_provenance_rejected(
    observation, changes
):
    payload = observation.model_dump()
    payload.update(changes)

    with pytest.raises(ValidationError):
        Observation(**payload)

def test_identity_independent_of_requested_date(record):
    first = normalize_observation(
        record,
        requested_date=date(2026, 12, 3),
        retrieved_at=RETRIEVED_AT,
    )

    second = normalize_observation(
        record,
        requested_date=REQUESTED_DATE,
        retrieved_at=RETRIEVED_AT,
    )

    assert first.requested_date != second.requested_date
    assert first.source_url != second.source_url

    assert observation_identity(first) == (
        observation_identity(second)
    )

    assert compare_observations(
        first, second
    ) == "duplicate"

def test_pipeline_preserves_provenance(record):
    result = process_izmir_payload(
        [record],
        requested_date=REQUESTED_DATE,
        retrieved_at=RETRIEVED_AT,
        now=RETRIEVED_AT,
    )

    assert len(result.historical_candidates) == 1

    observation = result.historical_candidates[0]

    assert observation.requested_date == REQUESTED_DATE
    assert observation.source_url == (
        BASE_URL + REQUESTED_DATE.isoformat()
    )

    assert result.live_alert_candidates == ()
