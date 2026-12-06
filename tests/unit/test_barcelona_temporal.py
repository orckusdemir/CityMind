"""Offline Barcelona temporal validation tests."""

from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime

import pytest

from citymind.ingestion.barcelona_json_parser import (
    BarcelonaRawMeasurement,
)

from citymind.ingestion.barcelona_temporal import (
    BarcelonaTemporalError,
    assess_barcelona_timestamp,
)


def measurement(**changes):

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
        raw_value="12.5",
        field_present=True,
    )

    return replace(item, **changes)


@pytest.mark.parametrize("hour", range(1, 25))
def test_all_hourly_fields_preserved(hour):

    result = assess_barcelona_timestamp(
        measurement(
            hour_index=hour,
            hour_field=f"h{hour:02d}",
        )
    )

    assert result.status == "unverified"
    assert result.hour_index == hour
    assert result.hour_field == f"h{hour:02d}"
    assert result.measured_at is None


def test_h24_does_not_roll_over():

    result = assess_barcelona_timestamp(
        measurement(
            hour_index=24,
            hour_field="h24",
        )
    )

    assert result.source_date == date(2026, 12, 3)
    assert result.measured_at is None


@pytest.mark.parametrize(
    "hour",
    [-1, 0, 25, 100],
)
def test_invalid_hour_index(hour):

    result = assess_barcelona_timestamp(
        measurement(hour_index=hour)
    )

    assert result.status == "invalid"
    assert result.reason == "hour_index_out_of_range"
    assert result.measured_at is None


@pytest.mark.parametrize(
    "field",
    [
        "",
        "h00",
        "h1",
        "h02",
        "h25",
        "H01",
        "h001",
        "h01\n",
        "h０１",
    ],
)
def test_hour_field_mismatch(field):

    result = assess_barcelona_timestamp(
        measurement(hour_field=field)
    )

    assert result.status == "invalid"
    assert result.reason == "hour_field_mismatch"


@pytest.mark.parametrize(
    "text",
    [
        "",
        "2026-12-02T00:00:00.000",
        "2026-12-04T00:00:00.000",
        "2026-12-03",
        "2026-12-03T00:00:00.000Z",
        "2026-12-03T01:00:00.000",
        "2026-02-30T00:00:00.000",
        "invalid",
    ],
)
def test_source_date_mismatch(text):

    result = assess_barcelona_timestamp(
        measurement(source_date_text=text)
    )

    assert result.status == "invalid"
    assert result.reason == "source_date_mismatch"
    assert result.measured_at is None


@pytest.mark.parametrize(
    "source_date",
    [
        date(2024, 2, 29),
        date(2026, 3, 29),
        date(2026, 10, 25),
        date(2026, 12, 31),
        date(2099, 1, 1),
    ],
)
def test_calendar_dates_without_timezone_assumptions(
    source_date,
):

    result = assess_barcelona_timestamp(
        measurement(
            source_date=source_date,
            source_date_text=(
                source_date.isoformat()
                + "T00:00:00.000"
            ),
            hour_field="h02",
            hour_index=2,
        )
    )

    assert result.status == "unverified"
    assert result.source_date == source_date
    assert result.measured_at is None


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        "2026-12-03",
        datetime(2026, 12, 3),
    ],
)
def test_invalid_date_type(value):

    with pytest.raises(BarcelonaTemporalError):
        assess_barcelona_timestamp(
            measurement(source_date=value)
        )


@pytest.mark.parametrize(
    "value",
    [None, True, 1.0, "1", []],
)
def test_invalid_hour_index_type(value):

    with pytest.raises(BarcelonaTemporalError):
        assess_barcelona_timestamp(
            measurement(hour_index=value)
        )


@pytest.mark.parametrize(
    "value",
    [None, True, 1, []],
)
def test_invalid_hour_field_type(value):

    with pytest.raises(BarcelonaTemporalError):
        assess_barcelona_timestamp(
            measurement(hour_field=value)
        )


@pytest.mark.parametrize(
    "value",
    [None, True, 123, []],
)
def test_invalid_date_text_type(value):

    with pytest.raises(BarcelonaTemporalError):
        assess_barcelona_timestamp(
            measurement(source_date_text=value)
        )


@pytest.mark.parametrize(
    "item",
    [None, {}, "timestamp", 123],
)
def test_invalid_measurement_object(item):

    with pytest.raises(BarcelonaTemporalError):
        assess_barcelona_timestamp(item)


@pytest.mark.parametrize(
    "changes",
    [
        {"source_date_text": "x" * 257},
        {"hour_field": "x" * 17},
    ],
)
def test_temporal_field_limits(changes):

    with pytest.raises(BarcelonaTemporalError):
        assess_barcelona_timestamp(
            measurement(**changes)
        )


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"hour_index": 25},
        {"hour_field": "h02"},
        {"source_date_text": "invalid"},
    ],
)
def test_analysis_and_alerts_remain_disabled(changes):

    result = assess_barcelona_timestamp(
        measurement(**changes)
    )

    assert result.measured_at is None
    assert result.eligible_for_historical_analysis is False
    assert result.eligible_for_live_alert is False


def test_temporal_result_immutable():

    result = assess_barcelona_timestamp(
        measurement()
    )

    with pytest.raises(FrozenInstanceError):
        result.status = "verified"


def test_source_provenance_preserved():

    item = measurement()

    result = assess_barcelona_timestamp(item)

    assert result.source_date == item.source_date

    assert (
        result.source_date_text
        == item.source_date_text
    )

    assert result.hour_field == item.hour_field
    assert result.hour_index == item.hour_index
