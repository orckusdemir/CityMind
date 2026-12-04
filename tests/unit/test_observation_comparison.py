from datetime import date, datetime, timedelta, timezone

import pytest

from citymind.ingestion.observation_schema import (
    NormalizedAirQualityObservation,
)

from citymind.ingestion.observation_comparison import (
    compare_observations,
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


def test_identical_observations(sample):
    first = make_observation(sample)
    second = make_observation(sample)

    assert compare_observations(
        first, second
    ) == "duplicate"


def test_different_retrieval_time(sample):
    first = make_observation(sample)

    second = make_observation(
        sample,
        retrieved_at=(
            sample["retrieved_at"]
            + timedelta(hours=2)
        ),
    )

    assert compare_observations(
        first, second
    ) == "duplicate"


def test_different_source_query(sample):
    first = make_observation(sample)

    second = make_observation(
        sample,
        source_url=(
            "https://openapi.izmir.bel.tr"
            "/api/ibb/cevre/havadegerleri/2026-12-03"
        ),
    )

    assert compare_observations(
        first, second
    ) == "duplicate"


@pytest.mark.parametrize(
    "changes",
    [
        {"value": 25.0},
        {"value": 0.0},
        {"value": 11.0001},
        {"region_name": "Different region"},
        {
            "value": None,
            "quality_status": "missing",
        },
        {
            "value": None,
            "quality_status": "invalid",
        },
        {
            "value": None,
            "quality_status": "quarantined",
        },
    ],
)
def test_conflicting_observations(sample, changes):
    first = make_observation(sample)
    second = make_observation(sample, **changes)

    assert compare_observations(
        first, second
    ) == "conflict"

    assert compare_observations(
        second, first
    ) == "conflict"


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
def test_distinct_observations(sample, changes):
    first = make_observation(sample)
    second = make_observation(sample, **changes)

    assert compare_observations(
        first, second
    ) == "distinct"

    assert compare_observations(
        second, first
    ) == "distinct"


@pytest.mark.parametrize(
    "status",
    ["missing", "invalid", "quarantined"],
)
def test_same_nonvalid_status(sample, status):
    first = make_observation(
        sample,
        value=None,
        quality_status=status,
    )

    second = make_observation(
        sample,
        value=None,
        quality_status=status,
    )

    assert compare_observations(
        first, second
    ) == "duplicate"


def test_different_nonvalid_status(sample):
    first = make_observation(
        sample,
        value=None,
        quality_status="missing",
    )

    second = make_observation(
        sample,
        value=None,
        quality_status="invalid",
    )

    assert compare_observations(
        first, second
    ) == "conflict"


def test_invalid_first_input(sample):
    with pytest.raises(TypeError):
        compare_observations(
            {},
            make_observation(sample),
        )


def test_invalid_second_input(sample):
    with pytest.raises(TypeError):
        compare_observations(
            make_observation(sample),
            {},
        )
