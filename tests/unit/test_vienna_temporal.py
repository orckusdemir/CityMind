"""Offline Vienna temporal validation tests."""

from dataclasses import FrozenInstanceError, replace
from datetime import datetime

import pytest

from citymind.ingestion.vienna_csv_parser import (
    ViennaRawMeasurement,
)

from citymind.ingestion.vienna_temporal import (
    ViennaTemporalError,
    assess_vienna_timestamp,
)

def measurement(
    raw="04.12.2026, 13:30",
    zone="MESZ",
):
    return ViennaRawMeasurement(
        station_candidate="TEST",
        pollutant="pm10",
        source_period="HMW",
        source_unit="µg/m³",
        source_timezone=zone,
        raw_timestamp=raw,
        raw_value="12,5",
    )

@pytest.mark.parametrize(
    "raw,expected",
    [
        (
            "04.12.2026, 13:30",
            datetime(2026, 12, 4, 13, 30),
        ),
        (
            "01.07.2026, 12:00",
            datetime(2026, 7, 1, 12, 0),
        ),
        (
            "29.02.2024, 00:00",
            datetime(2024, 2, 29),
        ),
        (
            "31.12.2026, 23:59",
            datetime(2026, 12, 31, 23, 59),
        ),
    ],
)
def test_valid_timestamp_remains_unverified(raw, expected):

    result = assess_vienna_timestamp(
        measurement(raw)
    )

    assert result.status == "unverified"
    assert result.local_timestamp == expected
    assert result.local_timestamp.tzinfo is None
    assert result.measured_at is None

@pytest.mark.parametrize(
    "raw",
    [
        "",
        "NE",
        "---",
    ],
)
def test_missing_timestamp(raw):

    result = assess_vienna_timestamp(
        measurement(raw)
    )

    assert result.status == "missing"
    assert result.measured_at is None
    assert result.local_timestamp is None

@pytest.mark.parametrize(
    "raw",
    [
        "31.02.2026, 13:30",
        "29.02.2026, 12:00",
        "04.13.2026, 12:00",
        "00.12.2026, 12:00",
        "04.12.2026, 24:00",
        "04.12.2026, 13:60",
        "2026-12-04T13:30:00Z",
        "04.12.2026, 13:30Z",
        "04.12.2026, 13:30+02:00",
        "4.12.2026, 13:30",
        "04.12.26, 13:30",
        "04.12.2026,13:30",
        "04.12.2026, 13:30:00",
        "04.12.2026, 13:30\n",
        " 04.12.2026, 13:30",
        "０４.12.2026, 13:30",
        "invalid",
    ],
)
def test_invalid_timestamp(raw):

    result = assess_vienna_timestamp(
        measurement(raw)
    )

    assert result.status == "invalid"
    assert result.measured_at is None
    assert result.local_timestamp is None

@pytest.mark.parametrize(
    "zone",
    [
        "",
        "UTC",
        "MEZ",
        "CET",
        "CEST",
        "Europe/Vienna",
        "+02:00",
        "mesz",
    ],
)
def test_unapproved_timezone_label(zone):

    result = assess_vienna_timestamp(
        measurement(zone=zone)
    )

    assert result.status == "invalid"
    assert result.measured_at is None

@pytest.mark.parametrize(
    "raw",
    [
        None,
        True,
        123,
        [],
    ],
)
def test_invalid_timestamp_type(raw):

    with pytest.raises(ViennaTemporalError):
        assess_vienna_timestamp(measurement(raw))

@pytest.mark.parametrize(
    "zone",
    [None, True, 2, []],
)
def test_invalid_timezone_type(zone):

    with pytest.raises(ViennaTemporalError):
        assess_vienna_timestamp(
            measurement(zone=zone)
        )

@pytest.mark.parametrize(
    "item",
    [None, {}, "timestamp", 123],
)
def test_invalid_measurement_object(item):

    with pytest.raises(ViennaTemporalError):
        assess_vienna_timestamp(item)

def test_oversized_timestamp():

    with pytest.raises(ViennaTemporalError):
        assess_vienna_timestamp(
            measurement("x" * 257)
        )

def test_oversized_timezone():

    with pytest.raises(ViennaTemporalError):
        assess_vienna_timestamp(
            measurement(zone="x" * 17)
        )

@pytest.mark.parametrize(
    "raw",
    [
        "29.03.2026, 02:30",
        "25.10.2026, 02:30",
    ],
)
def test_dst_transition_not_guessed(raw):

    result = assess_vienna_timestamp(
        measurement(raw)
    )

    assert result.status == "unverified"
    assert result.measured_at is None

@pytest.mark.parametrize(
    "raw",
    [
        "04.12.2026, 13:30",
        "",
        "invalid",
    ],
)
def test_analysis_and_alerts_disabled(raw):

    result = assess_vienna_timestamp(
        measurement(raw)
    )

    assert result.eligible_for_historical_analysis is False
    assert result.eligible_for_live_alert is False
    assert result.measured_at is None

def test_raw_temporal_provenance_preserved():

    item = measurement()

    result = assess_vienna_timestamp(item)

    assert result.raw_timestamp == item.raw_timestamp
    assert result.source_timezone == item.source_timezone

def test_temporal_assessment_immutable():

    result = assess_vienna_timestamp(measurement())

    with pytest.raises(FrozenInstanceError):
        result.status = "verified"
