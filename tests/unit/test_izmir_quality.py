import json

from dataclasses import replace
from datetime import date, datetime, timezone

import pytest

from citymind.ingestion.izmir_batch import (
    normalize_batch,
)

from citymind.ingestion.izmir_quality import (
    build_quality_report,
)


def record(**changes):

    return {
        "OlcumTarihi": "2026-12-03T00:00:00",
        "BolgeId": 6,
        "BolgeAdi": "Çiğli",
        "OlcumDegeri": "11",
        "GazId": 1,
        "GazAdi": "PM10",
        **changes,
    }


def batch(payload):

    return normalize_batch(
        payload,
        requested_date=date(2026, 12, 4),
        retrieved_at=datetime(
            2026, 12, 4, 14,
            tzinfo=timezone.utc,
        ),
    )


def report(payload):
    return build_quality_report(batch(payload))


def test_empty_report():

    result = report([])

    assert result.status == "empty"
    assert result.total_records == 0
    assert result.valid_input_ratio is None
    assert result.valid_accepted_ratio is None
    assert result.pollutants == ()


def test_clean_report():

    result = report([record()])

    assert result.status == "clean"
    assert result.valid_count == 1
    assert result.valid_input_ratio == 1.0
    assert result.valid_accepted_ratio == 1.0


@pytest.mark.parametrize(
    "raw,field",
    [
        (None, "missing_count"),
        ("", "missing_count"),
        ("NaN", "invalid_count"),
        ("-3.35", "quarantined_count"),
    ],
)
def test_unusable_report(raw, field):

    result = report([
        record(OlcumDegeri=raw),
    ])

    assert result.status == "unusable"
    assert result.valid_count == 0
    assert getattr(result, field) == 1
    assert result.valid_input_ratio == 0.0


def test_duplicate_report():

    result = report([record(), record()])

    assert result.status == "degraded"
    assert result.duplicate_count == 1
    assert result.valid_count == 1
    assert result.valid_input_ratio == 0.5
    assert result.valid_accepted_ratio == 1.0


def test_conflict_report():

    result = report([
        record(),
        record(OlcumDegeri="25"),
    ])

    assert result.status == "unusable"
    assert result.conflict_count == 2
    assert result.accepted_count == 0
    assert result.valid_accepted_ratio is None


def test_rejected_report():

    result = report([None, {}])

    assert result.status == "unusable"
    assert result.rejected_count == 2
    assert result.valid_count == 0


def test_mixed_quality_report():

    result = report([
        record(),
        record(),
        record(
            BolgeId=7,
            BolgeAdi="Bayraklı",
            OlcumDegeri=None,
        ),
        record(
            BolgeId=8,
            BolgeAdi="Synthetic region",
            OlcumDegeri="-1",
        ),
        record(
            GazId=2,
            GazAdi="SO2",
            OlcumDegeri="NaN",
        ),
        record(GazId=99),
    ])

    assert result.status == "degraded"
    assert result.total_records == 6
    assert result.accepted_count == 4
    assert result.valid_count == 1
    assert result.missing_count == 1
    assert result.invalid_count == 1
    assert result.quarantined_count == 1
    assert result.duplicate_count == 1
    assert result.rejected_count == 1
    assert result.conflict_count == 0
    assert result.region_count == 3
    assert result.pollutant_count == 2
    assert result.valid_input_ratio == 0.166667
    assert result.valid_accepted_ratio == 0.25


def test_pollutant_breakdown():

    result = report([
        record(),
        record(
            GazId=2,
            GazAdi="SO2",
            OlcumDegeri=None,
        ),
    ])

    pm10, so2 = result.pollutants

    assert pm10.pollutant == "pm10"
    assert pm10.valid == 1
    assert pm10.total == 1

    assert so2.pollutant == "so2"
    assert so2.missing == 1
    assert so2.total == 1


def test_live_alert_disabled():

    result = report([record()])

    assert result.eligible_for_live_alert_count == 0


def test_json_serialization():

    result = report([record()])

    decoded = json.loads(
        json.dumps(
            result.to_dict(),
            allow_nan=False,
        )
    )

    assert decoded["schema_version"] == 1
    assert decoded["provider_id"] == "izmir_municipality"
    assert decoded["pollutants"][0]["valid"] == 1


def test_invalid_input():

    with pytest.raises(TypeError):
        build_quality_report({})


def test_invalid_batch_accounting():

    invalid = replace(
        batch([record()]),
        total_records=100,
    )

    with pytest.raises(ValueError):
        build_quality_report(invalid)


def test_deterministic_report():

    payload = [record()]

    assert report(payload) == report(payload)
