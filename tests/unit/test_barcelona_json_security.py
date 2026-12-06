"""Barcelona JSON integrity and numeric security regression."""

import json
import math

from datetime import date

import pytest

from citymind.ingestion.barcelona_json_parser import (
    BarcelonaJSONError,
    parse_barcelona_json,
)

from citymind.ingestion.barcelona_pipeline import (
    process_barcelona_payload,
)

REQUESTED_DATE = date(2026, 12, 3)

def record(**changes):

    item = {
        "codi_ine": "08019",
        "codi_eoi": "TEST01",
        "nom_estacio": "Synthetic Station",
        "data": "2026-12-03T00:00:00.000",
        "contaminant": "NO2",
        "magnitud": "8",
        "unitats": "µg/m³",
        "h01": 12.5,
    }

    item.update(changes)

    return item

def encode(records):

    return json.dumps(
        records,
        ensure_ascii=True,
    ).encode("utf-8")

def numeric_payload(field, token):

    return encode([
        record(**{
            field: "NUMERIC_TEST_TOKEN"
        })
    ]).replace(
        b'"NUMERIC_TEST_TOKEN"',
        token.encode("ascii"),
    )

@pytest.mark.parametrize(
    "token",
    [
        "1e-999",
        "-1e-999",
        "1e-400",
        "-1e-400",
        "1e999",
        "-1e999",
        "1e309",
        "-1e309",
    ],
)
@pytest.mark.parametrize(
    "field",
    ["h01", "extra"],
)
def test_unsafe_float_rejected(field, token):

    with pytest.raises(BarcelonaJSONError):

        parse_barcelona_json(
            numeric_payload(field, token),
            REQUESTED_DATE,
        )

@pytest.mark.parametrize(
    "token",
    [
        "0",
        "0.0",
        "-0.0",
        "0e-999",
        "12.5",
        "1e-100",
        "1e100",
    ],
)
def test_safe_numeric_values_preserved(token):

    result = parse_barcelona_json(
        numeric_payload("h01", token),
        REQUESTED_DATE,
    )

    value = result.measurements[0].raw_value

    assert math.isfinite(value)
    assert value == float(token)

@pytest.mark.parametrize(
    "token",
    [
        str(2 ** 256),
        str(-(2 ** 256)),
        "9" * 1000,
    ],
)
@pytest.mark.parametrize(
    "field",
    ["h01", "extra"],
)
def test_oversized_integer_rejected(field, token):

    with pytest.raises(BarcelonaJSONError):

        parse_barcelona_json(
            numeric_payload(field, token),
            REQUESTED_DATE,
        )

def test_integer_boundary_preserved():

    value = 2 ** 256 - 1

    result = parse_barcelona_json(
        numeric_payload("h01", str(value)),
        REQUESTED_DATE,
    )

    assert result.measurements[0].raw_value == value

def test_oversized_float_token_rejected():

    token = "1." + "0" * 150

    with pytest.raises(BarcelonaJSONError):

        parse_barcelona_json(
            numeric_payload("h01", token),
            REQUESTED_DATE,
        )

def test_conflicting_station_names_rejected():

    data = encode([
        record(),
        record(
            nom_estacio="Different Station",
            contaminant="PM10",
            magnitud="10",
        ),
    ])

    with pytest.raises(
        BarcelonaJSONError,
        match="Conflicting station identity",
    ):
        parse_barcelona_json(
            data,
            REQUESTED_DATE,
        )

def test_consistent_station_names_allowed():

    data = encode([
        record(),
        record(
            contaminant="PM10",
            magnitud="10",
        ),
    ])

    result = parse_barcelona_json(
        data,
        REQUESTED_DATE,
    )

    assert result.station_count == 1
    assert result.record_count == 2

def test_conflicting_magnitude_rejected():

    data = encode([
        record(),
        record(magnitud="999"),
    ])

    with pytest.raises(
        BarcelonaJSONError,
        match="Conflicting pollutant magnitude",
    ):
        parse_barcelona_json(
            data,
            REQUESTED_DATE,
        )

def test_cross_station_magnitude_conflict_rejected():

    data = encode([
        record(),
        record(
            codi_eoi="TEST02",
            magnitud="999",
        ),
    ])

    with pytest.raises(BarcelonaJSONError):

        parse_barcelona_json(
            data,
            REQUESTED_DATE,
        )

def test_reverse_magnitude_conflict_rejected():

    data = encode([
        record(),
        record(contaminant="PM10"),
    ])

    with pytest.raises(
        BarcelonaJSONError,
        match="Conflicting magnitude pollutant",
    ):
        parse_barcelona_json(
            data,
            REQUESTED_DATE,
        )

def test_pm25_alias_duplicate_rejected():

    data = encode([
        record(
            contaminant="PM25",
            magnitud="9",
        ),
        record(
            contaminant="PM2.5",
            magnitud="9",
        ),
    ])

    with pytest.raises(
        BarcelonaJSONError,
        match="Duplicate source record",
    ):
        parse_barcelona_json(
            data,
            REQUESTED_DATE,
        )

def test_consistent_pollutant_across_stations():

    result = parse_barcelona_json(
        encode([
            record(),
            record(codi_eoi="TEST02"),
        ]),
        REQUESTED_DATE,
    )

    assert result.station_count == 2
    assert result.record_count == 2

@pytest.mark.parametrize(
    "field",
    [
        "h00",
        "h25",
        "h99",
        "h1",
        "h001",
        "H01",
        "H24",
        "h100",
    ],
)
def test_unexpected_hour_field_rejected(field):

    with pytest.raises(
        BarcelonaJSONError,
        match="Unexpected hourly field",
    ):
        parse_barcelona_json(
            encode([
                record(**{field: "12.5"})
            ]),
            REQUESTED_DATE,
        )

def test_underflow_cannot_reach_pipeline():

    with pytest.raises(BarcelonaJSONError):

        process_barcelona_payload(
            numeric_payload("h01", "1e-999"),
            REQUESTED_DATE,
        )

def test_actual_zero_remains_valid():

    result = process_barcelona_payload(
        numeric_payload("h01", "0.0"),
        REQUESTED_DATE,
    )

    first = result.measurements[0].normalized

    assert first.value == 0.0
    assert first.quality_status == "valid"

def test_normal_metadata_remains_supported():

    data = encode([
        record(
            latitud="41.3851",
            longitud="2.1734",
            municipi="Barcelona",
        )
    ])

    result = parse_barcelona_json(
        data,
        REQUESTED_DATE,
    )

    assert result.record_count == 1
    assert len(result.measurements) == 24
