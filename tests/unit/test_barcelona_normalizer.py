"""Offline Barcelona normalization security tests."""

import math

from dataclasses import FrozenInstanceError, replace
from datetime import date
from decimal import localcontext

import pytest

from citymind.ingestion.barcelona_json_parser import (
    BarcelonaRawMeasurement,
)

from citymind.ingestion.barcelona_normalizer import (
    BarcelonaNormalizationError,
    normalize_barcelona_value,
)


def measurement(raw="12.5", **changes):

    item = BarcelonaRawMeasurement(
        municipality_code="08019",
        station_candidate="TEST",
        station_name="Synthetic Station",
        source_date=date(2026, 12, 3),
        source_date_text="2026-12-03T00:00:00.000",
        pollutant_label="PM10",
        magnitude_code="10",
        source_unit="µg/m³",
        hour_field="h01",
        hour_index=1,
        raw_value=raw,
        field_present=True,
    )

    return replace(item, **changes)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("12.5", 12.5),
        (12.5, 12.5),
        ("12", 12.0),
        (12, 12.0),
        ("0", 0.0),
        (0, 0.0),
        (0.0, 0.0),
        ("0.001", 0.001),
        (" 12.5 ", 12.5),
        ("00012.50", 12.5),
        ("-0", 0.0),
        (-0.0, 0.0),
    ],
)
def test_valid_numeric_values(raw, expected):

    result = normalize_barcelona_value(
        measurement(raw)
    )

    assert result.value == expected
    assert result.quality_status == "valid"
    assert result.unit == "µg/m³"

    if expected == 0:
        assert math.copysign(1, result.value) == 1.0


@pytest.mark.parametrize(
    "label,expected",
    [
        ("PM2.5", "pm25"),
        ("PM25", "pm25"),
        ("PM10", "pm10"),
        ("NO2", "no2"),
        ("NO", "no"),
        ("NOX", "nox"),
        ("O3", "o3"),
        ("SO2", "so2"),
        ("CO", "co"),
    ],
)
def test_pollutant_mapping(label, expected):

    result = normalize_barcelona_value(
        measurement(pollutant_label=label)
    )

    assert result.pollutant == expected


@pytest.mark.parametrize(
    "unit",
    ["µg/m³", "µg/m3", "ug/m3"],
)
def test_microgram_unit_aliases(unit):

    result = normalize_barcelona_value(
        measurement(source_unit=unit)
    )

    assert result.value == 12.5
    assert result.unit == "µg/m³"


@pytest.mark.parametrize(
    "unit",
    ["mg/m³", "mg/m3"],
)
@pytest.mark.parametrize(
    "raw,expected",
    [
        ("0.42", 420.0),
        (0.42, 420.0),
        ("0.001", 1.0),
        (1, 1000.0),
        ("0", 0.0),
    ],
)
def test_co_conversion(unit, raw, expected):

    result = normalize_barcelona_value(
        measurement(
            raw,
            pollutant_label="CO",
            source_unit=unit,
        )
    )

    assert result.value == expected
    assert result.unit == "µg/m³"


@pytest.mark.parametrize(
    "raw,present,reason",
    [
        (None, False, "hour_field_absent"),
        (None, True, "explicit_null"),
        ("", True, "blank_measurement"),
        (" ", True, "blank_measurement"),
    ],
)
def test_missing_value_provenance(
    raw, present, reason
):

    result = normalize_barcelona_value(
        measurement(
            raw,
            field_present=present,
        )
    )

    assert result.value is None
    assert result.quality_status == "missing"
    assert result.reason == reason


@pytest.mark.parametrize(
    "raw",
    ["-3.5", -3.5, -1, "-0.001"],
)
def test_negative_value_quarantine(raw):

    result = normalize_barcelona_value(
        measurement(raw)
    )

    assert result.value is None
    assert result.quality_status == "quarantined"
    assert result.source.raw_value == raw


@pytest.mark.parametrize(
    "raw",
    [
        "NaN",
        "Infinity",
        "-Infinity",
        float("nan"),
        float("inf"),
        float("-inf"),
        "12,5",
        "1e3",
        "+12",
        "12 mg",
        "1 000",
        "abc",
        "１２",
        "12\n",
        "\t12",
        "\x0012",
        "9" * 65,
        10 ** 64,
        2 ** 257,
        "=1+1",
        ".5",
        "5.",
        "---",
        "NE",
    ],
)
def test_invalid_numeric_values(raw):

    result = normalize_barcelona_value(
        measurement(raw)
    )

    assert result.value is None
    assert result.quality_status == "invalid"


@pytest.mark.parametrize(
    "changes",
    [
        {"pollutant_label": "unknown"},
        {"pollutant_label": "pm10"},
        {"pollutant_label": []},
        {"source_unit": "ppm"},
        {"source_unit": "mg/m³"},
        {"source_unit": None},
    ],
)
def test_invalid_contracts(changes):

    with pytest.raises(BarcelonaNormalizationError):
        normalize_barcelona_value(
            measurement(**changes)
        )


@pytest.mark.parametrize(
    "raw",
    [True, False, [], {}],
)
def test_invalid_raw_types(raw):

    with pytest.raises(BarcelonaNormalizationError):
        normalize_barcelona_value(
            measurement(raw)
        )


@pytest.mark.parametrize(
    "flag",
    [0, 1, None, "true"],
)
def test_invalid_presence_flag(flag):

    with pytest.raises(BarcelonaNormalizationError):
        normalize_barcelona_value(
            measurement(field_present=flag)
        )


def test_inconsistent_missing_field():

    with pytest.raises(BarcelonaNormalizationError):
        normalize_barcelona_value(
            measurement(
                "12.5",
                field_present=False,
            )
        )


@pytest.mark.parametrize(
    "item",
    [None, {}, "12.5", 12],
)
def test_invalid_measurement_object(item):

    with pytest.raises(BarcelonaNormalizationError):
        normalize_barcelona_value(item)


def test_conversion_overflow():

    result = normalize_barcelona_value(
        measurement(
            1e308,
            pollutant_label="CO",
            source_unit="mg/m³",
        )
    )

    assert result.value is None
    assert result.quality_status == "invalid"


def test_decimal_context_independence():

    item = measurement(
        "0.1234567890123456789",
        pollutant_label="CO",
        source_unit="mg/m³",
    )

    expected = normalize_barcelona_value(item)

    with localcontext() as context:

        context.prec = 2

        actual = normalize_barcelona_value(item)

    assert actual == expected


def test_source_provenance_preserved():

    item = measurement(
        magnitude_code="UNVERIFIED"
    )

    result = normalize_barcelona_value(item)

    assert result.source is item
    assert result.source.magnitude_code == "UNVERIFIED"
    assert result.source.hour_field == "h01"


def test_result_immutable():

    result = normalize_barcelona_value(
        measurement()
    )

    with pytest.raises(FrozenInstanceError):
        result.value = 999


@pytest.mark.parametrize(
    "raw",
    ["12.5", None, "-3.5", "NaN"],
)
def test_analysis_and_alerts_disabled(raw):

    result = normalize_barcelona_value(
        measurement(raw)
    )

    assert result.eligible_for_historical_analysis is False
    assert result.eligible_for_live_alert is False
