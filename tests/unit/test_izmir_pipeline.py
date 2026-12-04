from datetime import date, datetime, timedelta, timezone

import pytest

from citymind.ingestion.izmir_municipality import (
    IzmirDataError,
    validate_payload_envelope,
)

from citymind.ingestion.izmir_pipeline import (
    process_izmir_payload,
)


REQUESTED_DATE = date(2026, 12, 4)

NOW = datetime(
    2026, 12, 4, 14,
    tzinfo=timezone.utc,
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


def process(payload, **changes):

    parameters = {
        "requested_date": REQUESTED_DATE,
        "retrieved_at": NOW,
        "now": NOW,
        **changes,
    }

    return process_izmir_payload(
        payload,
        **parameters,
    )


def test_envelope_preserves_bad_records():

    payload = [record(), None, {}]

    assert validate_payload_envelope(
        payload
    ) is payload


@pytest.mark.parametrize(
    "payload",
    [None, {}, "invalid", ()],
)
def test_invalid_envelope(payload):

    with pytest.raises(IzmirDataError):
        validate_payload_envelope(payload)


def test_oversized_envelope():

    with pytest.raises(IzmirDataError):
        validate_payload_envelope(
            [None] * 1001
        )


def test_empty_pipeline():

    result = process([])

    assert result.quality.status == "empty"
    assert result.assessed_observations == ()
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()


def test_valid_pipeline():

    result = process([record()])

    assert result.quality.status == "clean"
    assert result.quality.valid_count == 1
    assert len(result.assessed_observations) == 1
    assert len(result.historical_candidates) == 1
    assert result.live_alert_candidates == ()

    item = result.assessed_observations[0]

    assert item.observation_id.startswith("obs-v1-")
    assert item.observation.value == 11.0
    assert item.freshness.status == "unknown"


def test_pipeline_error_isolation():

    result = process([
        record(),
        None,
        {},
        record(GazId=99),
    ])

    assert result.quality.valid_count == 1
    assert result.quality.rejected_count == 3
    assert result.quality.status == "degraded"
    assert len(result.historical_candidates) == 1


def test_pipeline_duplicate_detection():

    result = process([
        record(),
        record(),
    ])

    assert result.quality.duplicate_count == 1
    assert len(result.assessed_observations) == 1


def test_pipeline_conflict_exclusion():

    result = process([
        record(),
        record(OlcumDegeri="25"),
    ])

    assert result.quality.conflict_count == 2
    assert result.quality.status == "unusable"
    assert result.assessed_observations == ()
    assert result.historical_candidates == ()


@pytest.mark.parametrize(
    "raw",
    [None, "NaN", "-3.35"],
)
def test_nonvalid_historical_exclusion(raw):

    result = process([
        record(OlcumDegeri=raw),
    ])

    assert len(result.assessed_observations) == 1
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()


def test_same_day_exclusion():

    result = process([
        record(
            OlcumTarihi="2026-12-04T00:00:00",
        ),
    ])

    assert result.quality.valid_count == 1
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()


def test_invalid_assessment_time():

    with pytest.raises(ValueError):

        process(
            [],
            now=datetime(2026, 12, 4),
        )


def test_future_retrieval_rejected():

    with pytest.raises(ValueError):

        process(
            [],
            retrieved_at=NOW + timedelta(hours=1),
        )


def test_pipeline_determinism():

    payload = [record()]

    assert process(payload) == process(payload)


def test_pipeline_does_not_mutate_payload():

    payload = [record()]
    original = [dict(payload[0])]

    process(payload)

    assert payload == original


def test_mixed_pipeline():

    result = process([
        record(),
        record(),
        record(
            BolgeId=7,
            BolgeAdi="Bayraklı",
            OlcumDegeri="13",
        ),
        record(
            BolgeId=7,
            BolgeAdi="Bayraklı",
            OlcumDegeri="25",
        ),
        record(
            BolgeId=8,
            BolgeAdi="Synthetic region",
            OlcumDegeri=None,
        ),
        {},
    ])

    assert result.quality.total_records == 6
    assert result.quality.valid_count == 1
    assert result.quality.missing_count == 1
    assert result.quality.duplicate_count == 1
    assert result.quality.conflict_count == 2
    assert result.quality.rejected_count == 1

    assert len(result.assessed_observations) == 2
    assert len(result.historical_candidates) == 1
    assert result.live_alert_candidates == ()
