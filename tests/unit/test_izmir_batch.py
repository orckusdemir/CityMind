from datetime import date, datetime, timezone
from itertools import permutations

import pytest

from citymind.ingestion.izmir_batch import (
    normalize_batch,
)

from citymind.ingestion.izmir_municipality import (
    IzmirDataError,
)


REQUESTED_DATE = date(2026, 12, 4)

RETRIEVED_AT = datetime(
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


def run_batch(payload):

    return normalize_batch(
        payload,
        requested_date=REQUESTED_DATE,
        retrieved_at=RETRIEVED_AT,
    )


def assert_accounting(result):

    assert result.total_records == (
        result.accepted_count
        + result.rejected_count
        + result.duplicate_count
        + result.conflict_count
    )


def test_empty_batch():

    result = run_batch([])

    assert result.total_records == 0
    assert result.observations == ()
    assert result.issues == ()
    assert_accounting(result)


def test_single_valid_record():

    result = run_batch([record()])

    assert result.accepted_count == 1
    assert result.observations[0].value == 11.0
    assert result.issues == ()
    assert_accounting(result)


def test_duplicate_records():

    result = run_batch([
        record(),
        record(),
        record(),
    ])

    assert result.accepted_count == 1
    assert result.duplicate_count == 2
    assert result.conflict_count == 0
    assert_accounting(result)


def test_conflicting_records():

    result = run_batch([
        record(),
        record(OlcumDegeri="25"),
    ])

    assert result.accepted_count == 0
    assert result.conflict_count == 2
    assert result.duplicate_count == 0
    assert_accounting(result)


@pytest.mark.parametrize(
    "values",
    list(permutations(["11", "11", "25"])),
)
def test_conflict_order_independence(values):

    result = run_batch([
        record(OlcumDegeri=value)
        for value in values
    ])

    assert result.accepted_count == 0
    assert result.conflict_count == 3
    assert result.duplicate_count == 0
    assert_accounting(result)


def test_distinct_regions():

    result = run_batch([
        record(),
        record(
            BolgeId=7,
            BolgeAdi="Bayraklı",
        ),
    ])

    assert result.accepted_count == 2
    assert_accounting(result)


def test_distinct_pollutants():

    result = run_batch([
        record(),
        record(
            GazId=2,
            GazAdi="SO2",
        ),
    ])

    assert result.accepted_count == 2
    assert_accounting(result)


@pytest.mark.parametrize(
    "bad_record",
    [
        None,
        {},
        "invalid",
        [],
        record(GazId=99),
        record(BolgeId=True),
        record(OlcumTarihi="invalid"),
    ],
)
def test_record_error_isolation(bad_record):

    result = run_batch([
        record(),
        bad_record,
    ])

    assert result.accepted_count == 1
    assert result.rejected_count == 1
    assert result.issues[0].record_index == 1
    assert result.issues[0].observation_id is None
    assert_accounting(result)


@pytest.mark.parametrize(
    "raw,status",
    [
        (None, "missing"),
        ("NaN", "invalid"),
        ("-3.35", "quarantined"),
    ],
)
def test_nonvalid_quality_preserved(raw, status):

    result = run_batch([
        record(OlcumDegeri=raw),
    ])

    assert result.accepted_count == 1

    observation = result.observations[0]

    assert observation.value is None
    assert observation.quality_status == status
    assert observation.eligible_for_live_alert is False

    assert_accounting(result)


def test_mixed_batch():

    result = run_batch([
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
            BolgeAdi="Bornova",
            OlcumDegeri="21",
        ),
        record(
            BolgeId=9,
            BolgeAdi="Alsancak",
            OlcumDegeri=None,
        ),
        record(
            BolgeId=10,
            BolgeAdi="Bergama",
            GazId=2,
            GazAdi="SO2",
            OlcumDegeri="-3.35",
        ),
        record(GazId=99),
    ])

    assert result.total_records == 8
    assert result.accepted_count == 4
    assert result.duplicate_count == 1
    assert result.conflict_count == 2
    assert result.rejected_count == 1

    assert [
        issue.record_index
        for issue in result.issues
    ] == [1, 2, 3, 7]

    assert [
        observation.quality_status
        for observation in result.observations
    ] == [
        "valid",
        "valid",
        "missing",
        "quarantined",
    ]

    assert_accounting(result)


@pytest.mark.parametrize(
    "payload",
    [None, {}, "invalid", ()],
)
def test_invalid_batch_structure(payload):

    with pytest.raises(IzmirDataError):
        run_batch(payload)


def test_maximum_batch_size():

    result = run_batch([
        record()
        for _ in range(1000)
    ])

    assert result.accepted_count == 1
    assert result.duplicate_count == 999
    assert_accounting(result)


def test_oversized_batch():

    with pytest.raises(IzmirDataError):
        run_batch([record()] * 1001)


def test_invalid_requested_date():

    with pytest.raises(IzmirDataError):

        normalize_batch(
            [],
            requested_date="2026-12-04",
            retrieved_at=RETRIEVED_AT,
        )


def test_invalid_retrieval_timestamp():

    with pytest.raises(IzmirDataError):

        normalize_batch(
            [],
            requested_date=REQUESTED_DATE,
            retrieved_at=datetime(2026, 12, 4),
        )
