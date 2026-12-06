"""Additional Vienna CSV boundary security tests."""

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


def headers():

    return [
        "Lumes;v2.10;04.12.26-13:30:00",
        ";".join(EXPECTED_COLUMNS),
        ";".join(EXPECTED_PERIODS),
        ";".join(EXPECTED_UNITS),
    ]


def station_row(station="TEST"):

    row = [""] * COLUMN_COUNT
    row[0] = station

    return row


def make_payload(rows, custom_headers=None, newline="\n"):

    lines = (
        headers()
        if custom_headers is None
        else list(custom_headers)
    )

    lines += [";".join(row) for row in rows]

    return (
        newline.join(lines) + newline
    ).encode("cp1252")


@pytest.mark.parametrize(
    "newline",
    ["\n", "\r\n", "\r"],
)
def test_supported_line_endings(newline):

    result = parse_vienna_csv(
        make_payload(
            [station_row()],
            newline=newline,
        )
    )

    assert result.station_count == 1
    assert len(result.measurements) == 11


def test_maximum_station_count():

    rows = [
        station_row(f"T{i}")
        for i in range(1000)
    ]

    result = parse_vienna_csv(make_payload(rows))

    assert result.station_count == 1000
    assert len(result.measurements) == 11000


@pytest.mark.parametrize("length", [255, 256])
def test_allowed_field_boundary(length):

    row = station_row()
    row[9] = "x" * length

    result = parse_vienna_csv(make_payload([row]))

    assert len(result.measurements[0].raw_value) == length


@pytest.mark.parametrize("length", [257, 1024, 4096])
def test_rejected_field_boundary(length):

    row = station_row()
    row[9] = "x" * length

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(make_payload([row]))


@pytest.mark.parametrize(
    "header_index,column_index,replacement",
    [
        (1, 9, "PM10"),
        (1, 13, "PM25"),
        (2, 13, "HMW"),
        (2, 14, "MW24"),
        (2, 24, "HMW"),
        (3, 9, "mg/m³"),
        (3, 24, "µg/m³"),
        (3, 8, "UTC"),
        (3, 8, "MEZ"),
    ],
)
def test_header_semantic_manipulation(
    header_index,
    column_index,
    replacement,
):

    custom_headers = headers()

    fields = custom_headers[header_index].split(";")
    fields[column_index] = replacement

    custom_headers[header_index] = ";".join(fields)

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(
            make_payload(
                [station_row()],
                custom_headers,
            )
        )


@pytest.mark.parametrize(
    "character",
    ["\x00", "\x01", "\x1f", "\x7f", "\xad"],
)
def test_disallowed_control_characters(character):

    row = station_row()
    row[9] = "12" + character

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(make_payload([row]))


def test_utf8_bom_rejected():

    data = b"\xef\xbb\xbf" + make_payload(
        [station_row()]
    )

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(data)


def test_duplicate_header_rejected():

    data = make_payload([station_row()])

    duplicate_header = (
        ";".join(EXPECTED_COLUMNS) + "\n"
    ).encode("cp1252")

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(data + duplicate_header)


def test_payload_over_byte_limit_rejected():

    data = b"x" * (MAX_CSV_BYTES + 1)

    with pytest.raises(ViennaCSVError):
        parse_vienna_csv(data)


def test_distinct_station_candidates_preserved():

    result = parse_vienna_csv(
        make_payload([
            station_row("TEST"),
            station_row("TEST2"),
        ])
    )

    stations = {
        item.station_candidate
        for item in result.measurements
    }

    assert stations == {"TEST", "TEST2"}


def test_column_contract_consistency():

    for column in POLLUTANT_COLUMNS:

        assert EXPECTED_PERIODS[
            column.value_index
        ] == column.source_period

        assert EXPECTED_UNITS[
            column.value_index
        ] == column.source_unit

        assert EXPECTED_UNITS[
            column.timestamp_index
        ] == "MESZ"

        assert EXPECTED_COLUMNS[
            column.value_index
        ].lower() == column.pollutant
