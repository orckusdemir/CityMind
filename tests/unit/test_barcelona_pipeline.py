"""Offline Barcelona ingestion pipeline tests."""

import json

from dataclasses import FrozenInstanceError
from datetime import date

import pytest

from citymind.ingestion.barcelona_json_parser import (
    BarcelonaJSONError,
    HOURLY_FIELDS,
)

from citymind.ingestion.barcelona_normalizer import (
    BarcelonaNormalizationError,
)

from citymind.ingestion.barcelona_pipeline import (
    process_barcelona_payload,
)


REQUESTED_DATE = date(2026, 12, 3)


def record(raw="12.5", **changes):

    item = {
        "codi_ine": "08019",
        "codi_eoi": "TEST01",
        "nom_estacio": "Synthetic Station",
        "data": "2026-12-03T00:00:00.000",
        "contaminant": "NO2",
        "magnitud": "8",
        "unitats": "µg/m³",
    }

    item.update({
        field: raw
        for field in HOURLY_FIELDS
    })

    item.update(changes)

    return item


def payload(records):

    return json.dumps(
        records,
        ensure_ascii=False,
    ).encode("utf-8")


def process(records):

    return process_barcelona_payload(
        payload(records),
        REQUESTED_DATE,
    )


def test_single_record_pipeline():

    result = process([record()])

    assert result.record_count == 1
    assert result.station_count == 1
    assert result.quality.total == 24
    assert len(result.measurements) == 24


def test_multiple_pollutant_pipeline():

    result = process([
        record(),
        record(
            contaminant="PM10",
            magnitud="10",
        ),
    ])

    assert result.record_count == 2
    assert result.station_count == 1
    assert result.quality.total == 48


def test_multiple_stations():

    result = process([
        record(),
        record(codi_eoi="TEST02"),
    ])

    assert result.station_count == 2
    assert result.quality.total == 48


def test_clean_numeric_quality():

    result = process([record()])

    assert result.quality.status == "clean"
    assert result.quality.valid == 24
    assert result.quality.valid_ratio == 1.0
    assert result.quality.temporal_unverified == 24


def test_mixed_quality_accounting():

    item = record()

    del item["h01"]

    item["h02"] = None
    item["h03"] = ""
    item["h04"] = "NaN"
    item["h05"] = "-3.5"

    result = process([item])
    quality = result.quality

    assert quality.total == 24
    assert quality.valid == 19
    assert quality.missing == 3
    assert quality.invalid == 1
    assert quality.quarantined == 1

    assert quality.absent_hour_fields == 1
    assert quality.explicit_null_fields == 1
    assert quality.blank_measurements == 1

    assert quality.valid_ratio == round(19 / 24, 6)
    assert quality.status == "degraded"


@pytest.mark.parametrize(
    "raw",
    [None, "", "NaN", "-3.5"],
)
def test_unusable_numeric_quality(raw):

    result = process([record(raw)])

    assert result.quality.status == "unusable"
    assert result.quality.valid == 0
    assert result.quality.valid_ratio == 0.0


def test_empty_dataset():

    result = process([])

    assert result.record_count == 0
    assert result.station_count == 0
    assert result.measurements == ()
    assert result.quality.status == "empty"
    assert result.quality.total == 0


def test_all_hour_fields_missing():

    item = record()

    for field in HOURLY_FIELDS:
        del item[field]

    result = process([item])

    assert result.quality.missing == 24
    assert result.quality.absent_hour_fields == 24
    assert result.quality.explicit_null_fields == 0


def test_all_explicit_null():

    result = process([record(None)])

    assert result.quality.missing == 24
    assert result.quality.explicit_null_fields == 24


def test_all_blank_measurements():

    result = process([record("")])

    assert result.quality.blank_measurements == 24
    assert result.quality.missing == 24


def test_co_unit_conversion():

    result = process([
        record(
            "0.42",
            contaminant="CO",
            unitats="mg/m³",
        )
    ])

    assert result.quality.valid == 24

    assert all(
        item.normalized.value == 420.0
        for item in result.measurements
    )


def test_zero_is_valid_measurement():

    result = process([record(0)])

    assert result.quality.valid == 24

    assert all(
        item.normalized.value == 0.0
        for item in result.measurements
    )


@pytest.mark.parametrize(
    "raw",
    ["12.5", None, "NaN", "-3.5"],
)
def test_analysis_gates_remain_closed(raw):

    result = process([record(raw)])

    assert result.normalized_observations == ()
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()

    for item in result.measurements:

        assert item.temporal.measured_at is None

        assert (
            item.eligible_for_historical_analysis
            is False
        )

        assert item.eligible_for_live_alert is False


def test_temporal_accounting():

    result = process([record()])

    assert result.quality.temporal_unverified == 24
    assert result.quality.temporal_invalid == 0


def test_h24_provenance_preserved():

    result = process([record()])

    last = result.measurements[-1]

    assert last.temporal.hour_index == 24
    assert last.temporal.hour_field == "h24"
    assert last.temporal.source_date == REQUESTED_DATE
    assert last.temporal.measured_at is None


def test_requested_date_preserved():

    result = process([record()])

    assert result.requested_date == REQUESTED_DATE

    assert all(
        item.normalized.source.source_date
        == REQUESTED_DATE
        for item in result.measurements
    )


def test_magnitude_provenance_preserved():

    result = process([
        record(magnitud="UNVERIFIED")
    ])

    assert all(
        item.normalized.source.magnitude_code
        == "UNVERIFIED"
        for item in result.measurements
    )


def test_possible_truncation_at_limit():

    result = process([
        record(codi_eoi=f"T{i}")
        for i in range(100)
    ])

    assert result.possible_truncation is True
    assert result.record_count == 100
    assert result.quality.total == 2400


def test_below_limit_not_flagged():

    result = process([record()])

    assert result.possible_truncation is False


def test_duplicate_source_record_rejected():

    with pytest.raises(BarcelonaJSONError):

        process([
            record(),
            record(),
        ])


def test_wrong_municipality_rejected():

    with pytest.raises(BarcelonaJSONError):
        process([
            record(codi_ine="28079")
        ])


def test_wrong_observation_date_rejected():

    with pytest.raises(BarcelonaJSONError):
        process([
            record(
                data="2026-12-02T00:00:00.000"
            )
        ])


@pytest.mark.parametrize(
    "changes",
    [
        {"contaminant": "UNKNOWN"},
        {"unitats": "ppm"},
        {"unitats": "mg/m³"},
    ],
)
def test_unsupported_contract_rejects_batch(changes):

    with pytest.raises(BarcelonaNormalizationError):
        process([record(**changes)])


@pytest.mark.parametrize(
    "invalid",
    [None, b"", b"invalid", b"\xff"],
)
def test_invalid_payload_rejected(invalid):

    with pytest.raises(BarcelonaJSONError):

        process_barcelona_payload(
            invalid,
            REQUESTED_DATE,
        )


def test_quality_dictionary():

    result = process([record()])

    report = result.quality.to_dict()

    assert report["total"] == 24
    assert report["valid"] == 24
    assert report["temporal_unverified"] == 24


def test_result_immutable():

    result = process([record()])

    with pytest.raises(FrozenInstanceError):
        result.record_count = 999


def test_quality_immutable():

    result = process([record()])

    with pytest.raises(FrozenInstanceError):
        result.quality.valid = 999


def test_assessed_measurement_immutable():

    result = process([record()])

    with pytest.raises(FrozenInstanceError):

        result.measurements[
            0
        ].eligible_for_live_alert = True


def test_deterministic_processing():

    data = [record()]

    assert process(data) == process(data)
