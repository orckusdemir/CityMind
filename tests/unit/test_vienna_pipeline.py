"""Offline Vienna ingestion pipeline regression tests."""

from dataclasses import FrozenInstanceError

import pytest

from citymind.ingestion.vienna_csv_parser import (
    COLUMN_COUNT,
    EXPECTED_COLUMNS,
    EXPECTED_PERIODS,
    EXPECTED_UNITS,
    POLLUTANT_COLUMNS,
    ViennaCSVError,
)

from citymind.ingestion.vienna_pipeline import (
    process_vienna_payload,
)

def station_row(
    station="TEST",
    raw="12,5",
    timestamp="04.12.2026, 13:30",
):

    row = [""] * COLUMN_COUNT
    row[0] = station

    for column in POLLUTANT_COLUMNS:
        row[column.timestamp_index] = timestamp
        row[column.value_index] = raw

    return row

def payload(rows):

    headers = [
        "Lumes;v2.10;04.12.26-13:30:00",
        ";".join(EXPECTED_COLUMNS),
        ";".join(EXPECTED_PERIODS),
        ";".join(EXPECTED_UNITS),
    ]

    lines = headers + [
        ";".join(row) for row in rows
    ]

    return (
        "\n".join(lines) + "\n"
    ).encode("cp1252")

def test_single_station_pipeline():

    result = process_vienna_payload(
        payload([station_row()])
    )

    assert result.station_count == 1
    assert len(result.measurements) == 11
    assert result.quality.total == 11

def test_multiple_station_pipeline():

    result = process_vienna_payload(
        payload([
            station_row("TEST1"),
            station_row("TEST2"),
        ])
    )

    assert result.station_count == 2
    assert result.quality.total == 22

def test_clean_numeric_quality():

    result = process_vienna_payload(
        payload([station_row()])
    )

    assert result.quality.status == "clean"
    assert result.quality.valid == 11
    assert result.quality.valid_ratio == 1.0

    assert result.quality.temporal_unverified == 11

def test_degraded_numeric_quality():

    row = station_row()

    row[9] = "NE"
    row[11] = "invalid"
    row[22] = "-3,35"

    result = process_vienna_payload(
        payload([row])
    )

    quality = result.quality

    assert quality.status == "degraded"
    assert quality.total == 11
    assert quality.valid == 8
    assert quality.missing == 1
    assert quality.invalid == 1
    assert quality.quarantined == 1

    assert quality.valid_ratio == round(8 / 11, 6)

@pytest.mark.parametrize(
    "raw",
    ["", "NE", "invalid", "-3,35"],
)
def test_unusable_numeric_quality(raw):

    result = process_vienna_payload(
        payload([station_row(raw=raw)])
    )

    assert result.quality.status == "unusable"
    assert result.quality.valid == 0
    assert result.quality.valid_ratio == 0.0

def test_empty_pipeline():

    result = process_vienna_payload(
        payload([])
    )

    assert result.station_count == 0
    assert result.measurements == ()
    assert result.quality.status == "empty"
    assert result.quality.total == 0
    assert result.quality.valid_ratio == 0.0

@pytest.mark.parametrize(
    "timestamp,field",
    [
        ("04.12.2026, 13:30", "temporal_unverified"),
        ("", "temporal_missing"),
        ("invalid", "temporal_invalid"),
    ],
)
def test_temporal_quality_counts(timestamp, field):

    result = process_vienna_payload(
        payload([
            station_row(timestamp=timestamp)
        ])
    )

    assert getattr(result.quality, field) == 11

def test_mixed_temporal_quality():

    row = station_row()

    row[8] = ""
    row[10] = "invalid"

    result = process_vienna_payload(
        payload([row])
    )

    assert result.quality.temporal_missing == 1
    assert result.quality.temporal_invalid == 1
    assert result.quality.temporal_unverified == 9

def test_co_unit_conversion_pipeline():

    result = process_vienna_payload(
        payload([station_row(raw="0,42")])
    )

    co = [
        item for item in result.measurements
        if item.normalized.source.pollutant == "co"
    ]

    assert len(co) == 2

    assert all(
        item.normalized.value == 420.0
        for item in co
    )

def test_numeric_accounting():

    result = process_vienna_payload(
        payload([
            station_row("VALID"),
            station_row("MISSING", raw="NE"),
            station_row("INVALID", raw="invalid"),
            station_row("NEGATIVE", raw="-1"),
        ])
    )

    quality = result.quality

    assert quality.total == 44
    assert quality.valid == 11
    assert quality.missing == 11
    assert quality.invalid == 11
    assert quality.quarantined == 11

def test_temporal_accounting():

    result = process_vienna_payload(
        payload([
            station_row("NORMAL"),
            station_row("MISSING", timestamp=""),
            station_row("INVALID", timestamp="invalid"),
        ])
    )

    quality = result.quality

    assert quality.total == 33

    assert (
        quality.temporal_unverified
        + quality.temporal_missing
        + quality.temporal_invalid
    ) == quality.total

@pytest.mark.parametrize(
    "raw",
    ["12,5", "NE", "invalid", "-3,35"],
)
def test_analysis_gates_remain_closed(raw):

    result = process_vienna_payload(
        payload([station_row(raw=raw)])
    )

    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()
    assert result.normalized_observations == ()

    for item in result.measurements:

        assert item.eligible_for_historical_analysis is False
        assert item.eligible_for_live_alert is False
        assert item.temporal.measured_at is None

def test_raw_provenance_preserved():

    result = process_vienna_payload(
        payload([
            station_row("TEST", raw="-3,35")
        ])
    )

    first = result.measurements[0]

    assert first.normalized.source.station_candidate == "TEST"
    assert first.normalized.source.raw_value == "-3,35"
    assert first.temporal.source_timezone == "MESZ"

    assert result.raw_file_timestamp == (
        "04.12.26-13:30:00"
    )

def test_quality_dictionary():

    result = process_vienna_payload(
        payload([station_row()])
    )

    report = result.quality.to_dict()

    assert report["total"] == 11
    assert report["status"] == "clean"
    assert report["temporal_unverified"] == 11

def test_immutable_pipeline_result():

    result = process_vienna_payload(
        payload([station_row()])
    )

    with pytest.raises(FrozenInstanceError):
        result.station_count = 999

def test_immutable_quality_report():

    result = process_vienna_payload(
        payload([station_row()])
    )

    with pytest.raises(FrozenInstanceError):
        result.quality.valid = 999

def test_immutable_assessed_measurement():

    result = process_vienna_payload(
        payload([station_row()])
    )

    with pytest.raises(FrozenInstanceError):
        result.measurements[0].eligible_for_live_alert = True

@pytest.mark.parametrize(
    "invalid",
    [
        b"",
        b"invalid csv",
        b"\x81",
        None,
    ],
)
def test_invalid_payload_rejected(invalid):

    with pytest.raises(ViennaCSVError):
        process_vienna_payload(invalid)

def test_duplicate_station_rejected():

    with pytest.raises(ViennaCSVError):
        process_vienna_payload(
            payload([
                station_row(),
                station_row(),
            ])
        )

def test_deterministic_processing():

    data = payload([station_row()])

    assert (
        process_vienna_payload(data)
        == process_vienna_payload(data)
    )
