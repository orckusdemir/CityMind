"""Vienna numeric and temporal safety boundary tests."""

import math

from dataclasses import replace
from decimal import localcontext

import pytest

from citymind.ingestion.vienna_csv_parser import (
    ViennaRawMeasurement,
)

from citymind.ingestion.vienna_normalizer import (
    normalize_vienna_value,
)

from citymind.ingestion.vienna_temporal import (
    assess_vienna_timestamp,
)


def measurement(raw="12,5", **changes):

    item = ViennaRawMeasurement(
        station_candidate="TEST",
        pollutant="pm10",
        source_period="HMW",
        source_unit="µg/m³",
        source_timezone="MESZ",
        raw_timestamp="04.12.2026, 13:30",
        raw_value=raw,
    )

    return replace(item, **changes)


@pytest.mark.parametrize(
    "raw",
    [
        "9" * 64,
        "0," + "0" * 61 + "1",
    ],
)
def test_numeric_boundaries_are_finite(raw):

    result = normalize_vienna_value(
        measurement(raw)
    )

    assert result.quality_status == "valid"
    assert math.isfinite(result.value)
    assert result.value > 0


def test_decimal_context_does_not_change_conversion():

    item = measurement(
        "0,12345678901234567890123456789",
        pollutant="co",
        source_unit="mg/m³",
    )

    expected = normalize_vienna_value(item)

    with localcontext() as context:

        context.prec = 2

        result = normalize_vienna_value(item)

    assert result == expected


@pytest.mark.parametrize(
    "raw",
    ["-0", "-0,0", "-000,000"],
)
def test_negative_zero_canonicalized(raw):

    result = normalize_vienna_value(
        measurement(raw)
    )

    assert result.quality_status == "valid"
    assert result.value == 0.0
    assert math.copysign(1, result.value) == 1.0


@pytest.mark.parametrize(
    "raw",
    [
        "-0," + "0" * 60 + "1",
        "-" + "9" * 63,
    ],
)
def test_negative_boundaries_quarantined(raw):

    result = normalize_vienna_value(
        measurement(raw)
    )

    assert result.quality_status == "quarantined"
    assert result.value is None
    assert result.source.raw_value == raw


@pytest.mark.parametrize(
    "raw",
    [
        "01.01.9999, 00:00",
        "01.01.2099, 12:00",
        "01.01.2030, 13:30",
        "01.01.0001, 00:00",
    ],
)
def test_unverified_calendar_times_never_eligible(raw):

    result = assess_vienna_timestamp(
        measurement(raw_timestamp=raw)
    )

    assert result.status == "unverified"
    assert result.measured_at is None
    assert result.eligible_for_historical_analysis is False
    assert result.eligible_for_live_alert is False


@pytest.mark.parametrize(
    "raw",
    [
        "29.03.2026, 02:00",
        "29.03.2026, 02:59",
        "25.10.2026, 02:00",
        "25.10.2026, 02:59",
    ],
)
def test_dst_boundaries_never_resolved_implicitly(raw):

    result = assess_vienna_timestamp(
        measurement(raw_timestamp=raw)
    )

    assert result.status == "unverified"
    assert result.measured_at is None


@pytest.mark.parametrize(
    "raw",
    ["NE", "---", "-3,35", "NaN", "12,5"],
)
def test_numeric_quality_never_grants_analysis_access(raw):

    result = normalize_vienna_value(
        measurement(raw)
    )

    assert result.eligible_for_historical_analysis is False
    assert result.eligible_for_live_alert is False
