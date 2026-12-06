"""Offline tests for the strict Vienna CSV parser."""

from dataclasses import FrozenInstanceError

import pytest

from citymind.ingestion.vienna_csv_parser import (
    COLUMN_COUNT,
    EXPECTED_COLUMNS,
    EXPECTED_PERIODS,
    EXPECTED_UNITS,
    MAX_CSV_BYTES,
    POLLUTANT_COLUMNS,
    ViennaCSVError,
    parse_vienna_csv,
)


HEADERS = [
    "Lumes;v2.10;04.12.26-13:30:00",
    ";".join(EXPECTED_COLUMNS),
    ";".join(EXPECTED_PERIODS),
    ";".join(EXPECTED_UNITS),
]


def station_row(station="TEST"):

    row = [""] * COLUMN_COUNT
    row[0] = station

    for column in POLLUTANT_COLUMNS:
        row[column.timestamp_index] = "04.12.2026, 13:30"
        row[column.value_index] = "12,5"

    return row


def payload(rows=None, headers=None):

    if rows is None:
        rows = [station_row()]

    if headers is None:
        headers = HEADERS

    lines = list(headers) + [
        ";".join(row) for row in rows
    ]

    return ("\n".join(lines) + "\n").encode("cp1252")


def test_header_dimensions():

    assert len(EXPECTED_COLUMNS) == 26
    assert len(EXPECTED_PERIODS) == 26
    assert len(EXPECTED_UNITS) == 26
    assert len(POLLUTANT_COLUMNS) == 11


def test_single_station():

    result = parse_vienna_csv(payload())

    assert result.station_count == 1
    assert len(result.measurements) == 11
    assert result.format_version == "v2.10"


def test_multiple_stations():

    result = parse_vienna_csv(payload([
        station_row("TEST1"),
        station_row("TEST2"),
    ]))

    assert result.station_count == 2
    assert len(result.measurements) == 22


def test_empty_dataset():

    result = parse_vienna_csv(payload([]))

    assert result.station_count == 0
    assert result.measurements == ()


def test_immutable_result():

    result = parse_vienna_csv(payload())

    with pytest.raises(FrozenInstanceError):
        result.station_count = 100


def test_immutable_measurement():

    result = parse_vienna_csv(payload())

    with pytest.raises(FrozenInstanceError):
        result.measurements[0].raw_value = "999"


def test_distinct_pollutant_periods():

    result = parse_vienna_csv(payload())

    combinations = {
        (item.pollutant, item.source_period)
        for item in result.measurements
    }

    assert len(combinations) == 11


def test_column_mapping():

    row = station_row()

    for column in POLLUTANT_COLUMNS:
        row[column.value_index] = str(column.value_index)

    result = parse_vienna_csv(payload([row]))

    expected = [
        str(index)
        for index in (9, 11, 13, 14, 16, 17, 19, 20, 22, 24, 25)
    ]

    assert [
        item.raw_value for item in result.measurements
    ] == expected


def test_carbon_monoxide_source_unit():

    result = parse_vienna_csv(payload())

    co = [
        item for item in result.measurements
        if item.pollutant == "co"
    ]

    assert len(co) == 2
    assert all(item.source_unit == "mg/m³" for item in co)


def test_raw_timestamp_preserved():

    result = parse_vienna_csv(payload())

    assert result.raw_file_timestamp == "04.12.26-13:30:00"

    assert all(
        item.raw_timestamp == "04.12.2026, 13:30"
        and item.source_timezone == "MESZ"
        for item in result.measurements
    )


@pytest.mark.parametrize("value", ["", "NE", "---", "-3,35"])
def test_raw_measurement_preserved(value):

    row = station_row()
    row[22] = value

    result = parse_vienna_csv(payload([row]))

    so2 = next(
        item for item in result.measurements
        if item.pollutant == "so2"
    )

    assert so2.raw_value == value


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        "",
        bytearray(b"test"),
        b"",
        b"x" * (MAX_CSV_BYTES + 1),
        b"\x81",
        b"\x00",
        b"\t",
    ],
)
def test_invalid_payload_rejected(invalid):

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(invalid)


@pytest.mark.parametrize(
    "metadata",
    [
        "Other;v2.10;04.12.26-13:30:00",
        "Lumes;v9.99;04.12.26-13:30:00",
        "Lumes;v2.10;invalid",
        "Lumes;v2.10;31.02.26-13:30:00",
        "Lumes;v2.10;04.12.26-25:30:00",
        "Lumes;v2.10",
        "Lumes;v2.10;04.12.26-13:30:00;unexpected",
    ],
)
def test_invalid_metadata_rejected(metadata):

    headers = list(HEADERS)
    headers[0] = metadata

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(payload(headers=headers))


@pytest.mark.parametrize("index", [1, 2, 3])
def test_unexpected_header_rejected(index):

    headers = list(HEADERS)
    headers[index] += ";unexpected"

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(payload(headers=headers))


@pytest.mark.parametrize("count", [0, 1, 2, 3])
def test_incomplete_header_rejected(count):

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(payload([], HEADERS[:count]))


@pytest.mark.parametrize("width", [1, 25, 27])
def test_invalid_row_width_rejected(width):

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(payload([["x"] * width]))


@pytest.mark.parametrize(
    "station",
    ["", "../TEST", "TEST STATION", "A" * 33],
)
def test_invalid_station_rejected(station):

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(payload([station_row(station)]))


def test_duplicate_station_rejected():

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(payload([
            station_row(),
            station_row(),
        ]))


def test_oversized_field_rejected():

    row = station_row()
    row[9] = "x" * 257

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(payload([row]))


def test_malformed_quoted_field_rejected():

    row = station_row()
    row[-1] = '"unterminated'

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(payload([row]))


def test_embedded_newline_rejected():

    row = station_row()
    row[9] = '"12\n34"'

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(payload([row]))


def test_station_limit_rejected():

    rows = []

    for index in range(1001):
        row = [""] * COLUMN_COUNT
        row[0] = f"T{index}"
        rows.append(row)

    with pytest.raises(
        ViennaCSVError,
        match="station limit",
    ):
        parse_vienna_csv(payload(rows))
