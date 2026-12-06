"""Offline Barcelona JSON parser security tests."""

import json

from dataclasses import FrozenInstanceError
from datetime import date, datetime

import pytest

from citymind.ingestion.barcelona_json_parser import (
    BarcelonaJSONError,
    MAX_JSON_BYTES,
    HOURLY_FIELDS,
    parse_barcelona_json,
)


REQUESTED_DATE = date(2026, 12, 3)


def record(**changes):

    item = {
        "codi_ine": "08019",
        "codi_eoi": "08019001",
        "nom_estacio": "Synthetic Test Station",
        "data": "2026-12-03T00:00:00.000",
        "contaminant": "NO2",
        "magnitud": "8",
        "unitats": "µg/m³",
    }

    item.update({
        field: "12.5"
        for field in HOURLY_FIELDS
    })

    item.update(changes)

    return item


def payload(records):

    return json.dumps(
        records,
        ensure_ascii=False,
    ).encode("utf-8")


def parse(records):

    return parse_barcelona_json(
        payload(records),
        REQUESTED_DATE,
    )


def test_single_record_expansion():

    result = parse([record()])

    assert result.record_count == 1
    assert result.station_count == 1
    assert len(result.measurements) == 24


def test_hour_sequence():

    result = parse([record()])

    assert [
        item.hour_index
        for item in result.measurements
    ] == list(range(1, 25))

    assert [
        item.hour_field
        for item in result.measurements
    ] == list(HOURLY_FIELDS)


def test_multiple_pollutants():

    result = parse([
        record(),
        record(
            contaminant="PM10",
            magnitud="10",
        ),
    ])

    assert result.record_count == 2
    assert result.station_count == 1
    assert len(result.measurements) == 48


def test_multiple_stations():

    result = parse([
        record(),
        record(codi_eoi="08019002"),
    ])

    assert result.station_count == 2
    assert len(result.measurements) == 48


def test_leading_zeros_preserved():

    result = parse([record()])

    first = result.measurements[0]

    assert first.municipality_code == "08019"
    assert first.station_candidate == "08019001"


def test_missing_hour_field_preserved():

    item = record()
    del item["h01"]

    result = parse([item])

    first = result.measurements[0]

    assert first.raw_value is None
    assert first.field_present is False


def test_explicit_null_preserved():

    result = parse([
        record(h01=None)
    ])

    first = result.measurements[0]

    assert first.raw_value is None
    assert first.field_present is True


@pytest.mark.parametrize(
    "value",
    ["0", 0, 0.0, "12.5", 12.5, "-3.5", ""],
)
def test_raw_value_preserved(value):

    result = parse([
        record(h01=value)
    ])

    first = result.measurements[0]

    assert first.raw_value == value
    assert type(first.raw_value) is type(value)


def test_hour_24_not_converted():

    result = parse([record()])

    last = result.measurements[-1]

    assert last.hour_field == "h24"
    assert last.hour_index == 24
    assert last.source_date == REQUESTED_DATE


def test_empty_dataset():

    result = parse([])

    assert result.record_count == 0
    assert result.station_count == 0
    assert result.measurements == ()


def test_immutable_result():

    result = parse([record()])

    with pytest.raises(FrozenInstanceError):
        result.record_count = 100


def test_immutable_measurement():

    result = parse([record()])

    with pytest.raises(FrozenInstanceError):
        result.measurements[0].raw_value = "999"


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        "",
        bytearray(b"[]"),
        b"",
        b"\xff",
        b"invalid",
        b"x" * (MAX_JSON_BYTES + 1),
    ],
)
def test_invalid_payload(invalid):

    with pytest.raises(BarcelonaJSONError):

        parse_barcelona_json(
            invalid,
            REQUESTED_DATE,
        )


@pytest.mark.parametrize(
    "invalid",
    [{}, None, 123, "array", True],
)
def test_invalid_json_envelope(invalid):

    with pytest.raises(BarcelonaJSONError):
        parse(invalid)


@pytest.mark.parametrize(
    "invalid",
    [None, True, [], "record", 123],
)
def test_invalid_record_object(invalid):

    with pytest.raises(BarcelonaJSONError):
        parse([invalid])


@pytest.mark.parametrize(
    "field",
    [
        "codi_ine",
        "codi_eoi",
        "nom_estacio",
        "data",
        "contaminant",
        "magnitud",
        "unitats",
    ],
)
def test_required_fields(field):

    item = record()
    del item[field]

    with pytest.raises(BarcelonaJSONError):
        parse([item])


@pytest.mark.parametrize(
    "municipality",
    ["8019", "28079", 8019, None, True],
)
def test_wrong_municipality_rejected(municipality):

    with pytest.raises(BarcelonaJSONError):
        parse([
            record(codi_ine=municipality)
        ])


@pytest.mark.parametrize(
    "source_date",
    [
        "2026-12-04T00:00:00.000",
        "2026-12-02T00:00:00.000",
        "2026-02-30T00:00:00.000",
        "2026-12-03",
        "2026-12-03T01:00:00.000",
        "2026-12-03T00:00:00.000Z",
        None,
    ],
)
def test_source_date_rejected(source_date):

    with pytest.raises(BarcelonaJSONError):
        parse([
            record(data=source_date)
        ])


@pytest.mark.parametrize(
    "invalid_date",
    [
        None,
        True,
        "2026-12-03",
        datetime(2026, 12, 3),
    ],
)
def test_invalid_requested_date(invalid_date):

    with pytest.raises(BarcelonaJSONError):

        parse_barcelona_json(
            b"[]",
            invalid_date,
        )


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        {},
        [],
        "x" * 257,
        "12\x00",
        2 ** 257,
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_hourly_value(value):

    with pytest.raises(BarcelonaJSONError):
        parse([
            record(h01=value)
        ])


def test_overflowing_float_rejected():

    data = payload([
        record(h01=123456789)
    ])

    data = data.replace(
        b"123456789",
        b"1e999",
    )

    with pytest.raises(BarcelonaJSONError):

        parse_barcelona_json(
            data,
            REQUESTED_DATE,
        )


@pytest.mark.parametrize(
    "data",
    [
        b'[{"h01":1,"h01":2}]',
        b'[{"extra":{"x":1,"x":2}}]',
        b'[NaN]',
        b'[Infinity]',
        b'[-Infinity]',
    ],
)
def test_ambiguous_json_rejected(data):

    with pytest.raises(BarcelonaJSONError):

        parse_barcelona_json(
            data,
            REQUESTED_DATE,
        )


def test_duplicate_record_rejected():

    with pytest.raises(BarcelonaJSONError):
        parse([
            record(),
            record(),
        ])


def test_record_limit_rejected():

    with pytest.raises(BarcelonaJSONError):
        parse([
            record(codi_eoi=f"T{i}")
            for i in range(101)
        ])


def test_maximum_record_expansion():

    result = parse([
        record(codi_eoi=f"T{i}")
        for i in range(100)
    ])

    assert result.record_count == 100
    assert result.station_count == 100
    assert len(result.measurements) == 2400

    assert result.possible_truncation is True


def test_below_limit_not_flagged_as_truncated():

    result = parse([record()])

    assert result.possible_truncation is False


def test_deterministic_processing():

    data = payload([record()])

    assert (
        parse_barcelona_json(
            data,
            REQUESTED_DATE,
        )
        == parse_barcelona_json(
            data,
            REQUESTED_DATE,
        )
    )
