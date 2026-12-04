import pytest

from citymind.ingestion.izmir_municipality import (
    IzmirDataError,
)

from citymind.ingestion.izmir_normalizer import (
    normalize_pollutant,
    normalize_value,
)


@pytest.mark.parametrize(
    "gas_id,gas_name,expected",
    [
        (1, "PM10", "pm10"),
        (1, "pm10", "pm10"),
        (1, " PM10 ", "pm10"),
        (2, "SO2", "so2"),
        (2, "SO₂", "so2"),
        (2, "so2", "so2"),
    ],
)
def test_valid_pollutant(
    gas_id, gas_name, expected
):
    assert normalize_pollutant(
        gas_id, gas_name
    ) == expected


@pytest.mark.parametrize(
    "gas_id,gas_name",
    [
        (1, "SO2"),
        (2, "PM10"),
        (3, "PM25"),
        (1, "PM2.5"),
        (0, "PM10"),
        (True, "PM10"),
        ("1", "PM10"),
        (1.0, "PM10"),
        (None, "PM10"),
        (1, None),
        (1, ""),
        (1, "x" * 33),
    ],
)
def test_invalid_pollutant(gas_id, gas_name):

    with pytest.raises(IzmirDataError):
        normalize_pollutant(gas_id, gas_name)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("11", 11.0),
        ("0", 0.0),
        ("12.5", 12.5),
        (" 11 ", 11.0),
        ("+12", 12.0),
        ("-0", 0.0),
        (11, 11.0),
        (12.5, 12.5),
        (0, 0.0),
    ],
)
def test_valid_values(raw, expected):

    assert normalize_value(raw) == (
        expected, "valid"
    )


@pytest.mark.parametrize(
    "raw",
    [None, "", " ", "\t"],
)
def test_missing_values(raw):

    assert normalize_value(raw) == (
        None, "missing"
    )


@pytest.mark.parametrize(
    "raw",
    [
        "-1",
        "-3.35",
        -1,
        -0.01,
    ],
)
def test_negative_values(raw):

    assert normalize_value(raw) == (
        None, "quarantined"
    )


@pytest.mark.parametrize(
    "raw",
    [
        "NaN",
        "Infinity",
        "-Infinity",
        float("nan"),
        float("inf"),
        float("-inf"),
        "abc",
        "12,5",
        "1e3",
        "1_000",
        "12 mg/m3",
        True,
        False,
        [],
        {},
        "9" * 65,
        10 ** 400,
    ],
)
def test_invalid_values(raw):

    assert normalize_value(raw) == (
        None, "invalid"
    )


from datetime import date, datetime, timezone

from citymind.ingestion.izmir_normalizer import (
    normalize_observation_date,
    normalize_region,
    normalize_observation,
)


@pytest.mark.parametrize(
    "raw,expected",
    [
        (
            "2026-12-03T00:00:00",
            date(2026, 12, 3),
        ),
        (
            "2024-02-29T00:00:00",
            date(2024, 2, 29),
        ),
        (
            "2026-01-01T00:00:00",
            date(2026, 1, 1),
        ),
    ],
)
def test_valid_observation_date(raw, expected):
    assert normalize_observation_date(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        None,
        20261203,
        "",
        "2026-12-03",
        "2026-02-30T00:00:00",
        "2026-13-01T00:00:00",
        "2026-12-03T12:00:00",
        "2026-12-03T00:00:00Z",
        "2026-12-03T00:00:00+03:00",
        "2026-12-03T00:00:00.000",
        " 2026-12-03T00:00:00",
        "0000-01-01T00:00:00",
    ],
)
def test_invalid_observation_date(raw):
    with pytest.raises(IzmirDataError):
        normalize_observation_date(raw)


@pytest.mark.parametrize(
    "region_id,region_name,expected",
    [
        (6, "Çiğli", ("6", "Çiğli")),
        (7, "Bayraklı", ("7", "Bayraklı")),
        (5, " Şirinyer ", ("5", "Şirinyer")),
    ],
)
def test_valid_region(
    region_id, region_name, expected
):
    assert normalize_region(
        region_id, region_name
    ) == expected


@pytest.mark.parametrize(
    "region_id,region_name",
    [
        (0, "Çiğli"),
        (-1, "Çiğli"),
        (True, "Çiğli"),
        ("6", "Çiğli"),
        (6.0, "Çiğli"),
        (None, "Çiğli"),
        (6, None),
        (6, ""),
        (6, " "),
        (6, "x" * 201),
        (6, "Çiğli\n"),
        (6, "Çiğli\x00"),
        (2147483648, "Çiğli"),
    ],
)
def test_invalid_region(region_id, region_name):
    with pytest.raises(IzmirDataError):
        normalize_region(region_id, region_name)


@pytest.fixture
def sample_observation():
    return {
        "OlcumTarihi": "2026-12-03T00:00:00",
        "BolgeId": 6,
        "BolgeAdi": "Çiğli",
        "OlcumDegeri": "11",
        "GazId": 1,
        "GazAdi": "PM10",
    }


RETRIEVED_AT = datetime(
    2026, 12, 4, 14, 0,
    tzinfo=timezone.utc,
)


def test_complete_observation(sample_observation):

    result = normalize_observation(
        sample_observation,
        requested_date=date(2026, 12, 4),
        retrieved_at=RETRIEVED_AT,
    )

    assert result.city_id == "izmir"
    assert result.country_code == "TR"
    assert result.provider_id == "izmir_municipality"
    assert result.source_type == "physical_measurement"
    assert result.region_id == "6"
    assert result.region_name == "Çiğli"
    assert result.station_id is None
    assert result.pollutant == "pm10"
    assert result.value == 11.0
    assert result.unit == "µg/m³"
    assert result.quality_status == "valid"
    assert result.averaging_period == "daily"
    assert result.observation_date == date(2026, 12, 3)
    assert result.measured_at is None
    assert result.retrieved_at == RETRIEVED_AT
    assert result.eligible_for_live_alert is False
    assert result.schema_version == 1
    assert result.source_url.endswith("/2026-12-04")


@pytest.mark.parametrize(
    "raw,status",
    [
        (None, "missing"),
        ("", "missing"),
        ("NaN", "invalid"),
        ("-3.35", "quarantined"),
    ],
)
def test_nonvalid_observation(
    sample_observation, raw, status
):
    sample_observation["OlcumDegeri"] = raw

    result = normalize_observation(
        sample_observation,
        requested_date=date(2026, 12, 4),
        retrieved_at=RETRIEVED_AT,
    )

    assert result.value is None
    assert result.quality_status == status
    assert result.eligible_for_live_alert is False


def test_future_observation_rejected(
    sample_observation,
):
    with pytest.raises(IzmirDataError):
        normalize_observation(
            sample_observation,
            requested_date=date(2026, 12, 2),
            retrieved_at=RETRIEVED_AT,
        )


def test_naive_retrieval_rejected(
    sample_observation,
):
    with pytest.raises(IzmirDataError):
        normalize_observation(
            sample_observation,
            requested_date=date(2026, 12, 4),
            retrieved_at=datetime(2026, 12, 4),
        )


def test_missing_field_rejected(
    sample_observation,
):
    del sample_observation["GazAdi"]

    with pytest.raises(IzmirDataError):
        normalize_observation(
            sample_observation,
            requested_date=date(2026, 12, 4),
            retrieved_at=RETRIEVED_AT,
        )
