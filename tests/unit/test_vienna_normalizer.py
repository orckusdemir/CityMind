"""Offline Vienna numeric normalization regression tests."""

from dataclasses import FrozenInstanceError, replace

import pytest

from citymind.ingestion.vienna_csv_parser import (
    POLLUTANT_COLUMNS,
    ViennaRawMeasurement,
)

from citymind.ingestion.vienna_normalizer import (
    ViennaNormalizationError,
    normalize_vienna_value,
)


def measurement(raw="12,5", **overrides):

    item = ViennaRawMeasurement(
        station_candidate="TEST",
        pollutant="pm10",
        source_period="HMW",
        source_unit="µg/m³",
        source_timezone="MESZ",
        raw_timestamp="04.12.2026, 13:30",
        raw_value=raw,
    )

    return replace(item, **overrides)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("0", 0.0),
        ("12", 12.0),
        ("12,5", 12.5),
        ("0,001", 0.001),
        (" 12,5 ", 12.5),
        ("00012,50", 12.5),
        ("-0", 0.0),
    ],
)
def test_valid_numeric_value(raw, expected):

    result = normalize_vienna_value(measurement(raw))

    assert result.value == expected
    assert result.quality_status == "valid"
    assert result.unit == "µg/m³"


@pytest.mark.parametrize("column", POLLUTANT_COLUMNS)
def test_all_supported_contracts(column):

    result = normalize_vienna_value(
        measurement(
            "1,25",
            pollutant=column.pollutant,
            source_period=column.source_period,
            source_unit=column.source_unit,
        )
    )

    expected = (
        1250.0
        if column.source_unit == "mg/m³"
        else 1.25
    )

    assert result.value == expected
    assert result.quality_status == "valid"


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("0,42", 420.0),
        ("0,001", 1.0),
        ("1,5", 1500.0),
        ("0", 0.0),
    ],
)
def test_co_unit_conversion(raw, expected):

    result = normalize_vienna_value(
        measurement(
            raw,
            pollutant="co",
            source_unit="mg/m³",
        )
    )

    assert result.value == expected
    assert result.unit == "µg/m³"


@pytest.mark.parametrize(
    "raw",
    ["", "NE", "---", " ", " NE "],
)
def test_missing_measurements(raw):

    result = normalize_vienna_value(measurement(raw))

    assert result.value is None
    assert result.quality_status == "missing"


@pytest.mark.parametrize(
    "raw",
    ["-3,35", "-1", "-0,001"],
)
def test_negative_measurement_quarantined(raw):

    result = normalize_vienna_value(measurement(raw))

    assert result.value is None
    assert result.quality_status == "quarantined"
    assert result.source.raw_value == raw


@pytest.mark.parametrize(
    "raw",
    [
        "NaN",
        "Infinity",
        "-Infinity",
        "abc",
        "1e3",
        "1.25",
        "1,2,3",
        "+12",
        "12 mg",
        "1 000",
        "１２",
        "12\n",
        "\t12",
        "\x0012",
        "9" * 65,
        "=1+1",
        ",5",
        "5,",
        "--1",
    ],
)
def test_invalid_numeric_values(raw):

    result = normalize_vienna_value(measurement(raw))

    assert result.value is None
    assert result.quality_status == "invalid"


@pytest.mark.parametrize(
    "overrides",
    [
        {"pollutant": "unknown"},
        {"source_period": "daily"},
        {"source_unit": "ppm"},
        {"source_unit": "mg/m³"},
        {"pollutant": "co"},
        {"pollutant": []},
        {"source_period": None},
    ],
)
def test_unsupported_contract_rejected(overrides):

    with pytest.raises(ViennaNormalizationError):
        normalize_vienna_value(
            measurement(**overrides)
        )


@pytest.mark.parametrize(
    "raw",
    [None, True, 12, 12.5, []],
)
def test_invalid_raw_type(raw):

    with pytest.raises(ViennaNormalizationError):
        normalize_vienna_value(measurement(raw))


@pytest.mark.parametrize(
    "item",
    [None, {}, "12,5", 12],
)
def test_invalid_measurement_object(item):

    with pytest.raises(ViennaNormalizationError):
        normalize_vienna_value(item)


def test_source_provenance_preserved():

    item = measurement("12,5")
    result = normalize_vienna_value(item)

    assert result.source is item
    assert result.source.raw_timestamp == (
        "04.12.2026, 13:30"
    )
    assert result.source.source_timezone == "MESZ"


def test_normalized_result_immutable():

    result = normalize_vienna_value(measurement())

    with pytest.raises(FrozenInstanceError):
        result.value = 999


@pytest.mark.parametrize(
    "raw",
    ["12,5", "NE", "-3,35", "NaN"],
)
def test_analysis_and_alerts_disabled(raw):

    result = normalize_vienna_value(measurement(raw))

    assert result.eligible_for_historical_analysis is False
    assert result.eligible_for_live_alert is False
