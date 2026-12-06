"""Persistent offline quota tests."""

import sqlite3

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from citymind.city_quota import (
    CityQuotaManager,
    QuotaLimits,
    QuotaError,
    QuotaExceeded,
)
from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
    LicensePolicyViolation,
)


NOW = datetime(
    2026, 12, 6, 12, 0,
    tzinfo=timezone.utc,
)

CITIES = ("izmir", "vienna", "barcelona")

LIMITS = QuotaLimits(
    global_daily=5,
    izmir_daily=3,
    vienna_daily=3,
    barcelona_daily=3,
)


def manager(path, **changes):
    arguments = {
        "limits": LIMITS,
        "origin": DataOrigin.SYNTHETIC_FIXTURE,
        "purpose": DataUsagePurpose.OFFLINE_TEST,
    }

    arguments.update(changes)

    return CityQuotaManager(path, **arguments)


def reserve(instance, city="izmir", **changes):
    arguments = {
        "now": NOW,
        "units": 1,
        "estimated_cost_micros": 0,
        "paid_fallback": False,
    }

    arguments.update(changes)

    return instance.reserve(city, **arguments)


def test_default_limits_deny(tmp_path):
    instance = manager(
        tmp_path / "quota.db",
        limits=QuotaLimits(),
    )

    with pytest.raises(QuotaExceeded):
        reserve(instance)


@pytest.mark.parametrize("city", CITIES)
def test_initial_snapshot(tmp_path, city):
    instance = manager(tmp_path / "quota.db")
    snapshot = instance.snapshot(city, now=NOW)

    assert snapshot.city_used == 0
    assert snapshot.global_used == 0
    assert snapshot.available == 3


@pytest.mark.parametrize("city", CITIES)
def test_reservation(tmp_path, city):
    instance = manager(tmp_path / "quota.db")

    snapshot = reserve(instance, city, units=2)

    assert snapshot.city_used == 2
    assert snapshot.global_used == 2
    assert snapshot.city_remaining == 1
    assert snapshot.global_remaining == 3
    assert snapshot.available == 1


@pytest.mark.parametrize("city", CITIES)
def test_city_limit(tmp_path, city):
    instance = manager(tmp_path / "quota.db")

    reserve(instance, city, units=3)

    with pytest.raises(QuotaExceeded):
        reserve(instance, city)

    assert instance.snapshot(
        city, now=NOW
    ).city_used == 3


def test_global_limit(tmp_path):
    instance = manager(tmp_path / "quota.db")

    reserve(instance, "izmir", units=3)
    reserve(instance, "vienna", units=2)

    with pytest.raises(QuotaExceeded):
        reserve(instance, "barcelona")

    assert instance.snapshot(
        "barcelona", now=NOW
    ).global_used == 5


def test_rejected_reservation_not_charged(tmp_path):
    instance = manager(tmp_path / "quota.db")

    with pytest.raises(QuotaExceeded):
        reserve(instance, units=4)

    snapshot = instance.snapshot("izmir", now=NOW)

    assert snapshot.city_used == 0
    assert snapshot.global_used == 0


def test_persistence_after_restart(tmp_path):
    path = tmp_path / "quota.db"

    reserve(manager(path), units=2)

    snapshot = manager(path).snapshot(
        "izmir", now=NOW
    )

    assert snapshot.city_used == 2
    assert snapshot.global_used == 2


def test_lower_limit_preserves_usage(tmp_path):
    path = tmp_path / "quota.db"

    reserve(manager(path), units=3)

    instance = manager(
        path,
        limits=QuotaLimits(
            global_daily=2,
            izmir_daily=1,
        ),
    )

    snapshot = instance.snapshot("izmir", now=NOW)

    assert snapshot.city_used == 3
    assert snapshot.available == 0

    with pytest.raises(QuotaExceeded):
        reserve(instance)


def test_daily_reset(tmp_path):
    instance = manager(tmp_path / "quota.db")

    reserve(instance, units=3)

    tomorrow = NOW + timedelta(days=1)

    snapshot = instance.snapshot(
        "izmir", now=tomorrow
    )

    assert snapshot.city_used == 0
    assert snapshot.global_used == 0
    assert snapshot.available == 3


def test_calendar_rollback_after_restart(tmp_path):
    path = tmp_path / "quota.db"

    manager(path).snapshot(
        "izmir",
        now=NOW + timedelta(days=1),
    )

    with pytest.raises(QuotaError):
        manager(path).snapshot("izmir", now=NOW)


def test_utc_day_normalization(tmp_path):
    instance = manager(tmp_path / "quota.db")

    timestamp = NOW.replace(hour=23)

    local = timestamp.astimezone(
        timezone(timedelta(hours=3))
    )

    reserve(instance, now=timestamp)

    snapshot = instance.snapshot(
        "izmir", now=local
    )

    assert snapshot.day == "2026-12-06"
    assert snapshot.city_used == 1


@pytest.mark.parametrize(
    "value",
    [-1, 1_000_001, True, 1.0, "1", None],
)
def test_invalid_limit(value):
    with pytest.raises(ValueError):
        QuotaLimits(global_daily=value)


@pytest.mark.parametrize(
    "value",
    [0, -1, 1_000_001, True, 1.0, "1", None],
)
def test_invalid_units(tmp_path, value):
    with pytest.raises(ValueError):
        reserve(
            manager(tmp_path / "quota.db"),
            units=value,
        )


@pytest.mark.parametrize(
    "cost",
    [-1, 1, 100, True, False, 0.0, "0", None],
)
def test_nonzero_or_unknown_cost_blocked(tmp_path, cost):
    instance = manager(tmp_path / "quota.db")

    with pytest.raises(QuotaError):
        reserve(
            instance,
            estimated_cost_micros=cost,
        )

    assert instance.snapshot(
        "izmir", now=NOW
    ).global_used == 0


@pytest.mark.parametrize(
    "fallback",
    [True, None, 0, 1, "false"],
)
def test_paid_fallback_blocked(tmp_path, fallback):
    with pytest.raises(QuotaError):
        reserve(
            manager(tmp_path / "quota.db"),
            paid_fallback=fallback,
        )


@pytest.mark.parametrize(
    "origin",
    [DataOrigin.REAL_PROVIDER, DataOrigin.UNKNOWN],
)
def test_unapproved_origin(tmp_path, origin):
    with pytest.raises(LicensePolicyViolation):
        manager(
            tmp_path / "quota.db",
            origin=origin,
        )


@pytest.mark.parametrize(
    "purpose",
    [
        item for item in DataUsagePurpose
        if item is not DataUsagePurpose.OFFLINE_TEST
    ],
)
def test_unapproved_purpose(tmp_path, purpose):
    with pytest.raises(LicensePolicyViolation):
        manager(
            tmp_path / "quota.db",
            purpose=purpose,
        )


def test_unknown_city(tmp_path):
    with pytest.raises(ValueError):
        reserve(
            manager(tmp_path / "quota.db"),
            "istanbul",
        )


def test_naive_timestamp(tmp_path):
    with pytest.raises(ValueError):
        reserve(
            manager(tmp_path / "quota.db"),
            now=NOW.replace(tzinfo=None),
        )


def test_storage_failure_closed(tmp_path):
    with pytest.raises(QuotaError):
        manager(
            tmp_path / "missing" / "quota.db"
        )


def test_corrupt_database_blocked(tmp_path):
    path = tmp_path / "quota.db"
    path.write_bytes(b"invalid database")

    with pytest.raises(QuotaError):
        manager(path)


def test_only_quota_metadata_persisted(tmp_path):
    path = tmp_path / "quota.db"

    reserve(manager(path))

    with sqlite3.connect(path) as connection:
        columns = connection.execute(
            "PRAGMA table_info(city_quota_usage)"
        ).fetchall()

    assert {column[1] for column in columns} == {
        "day", "city_id", "used",
    }


def test_no_operational_permissions(tmp_path):
    snapshot = reserve(
        manager(tmp_path / "quota.db")
    )

    assert snapshot.network_authorized is False
    assert snapshot.paid_fallback_allowed is False


def test_concurrent_reservations(tmp_path):
    path = tmp_path / "quota.db"

    first = manager(path)
    second = manager(path)

    def attempt(index):
        instance = first if index % 2 else second

        try:
            reserve(instance)
            return True
        except QuotaExceeded:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(attempt, range(12)))

    assert results.count(True) == 3
    assert results.count(False) == 9

    assert first.snapshot(
        "izmir", now=NOW
    ).global_used == 3


def test_concurrent_global_limit(tmp_path):
    instance = manager(tmp_path / "quota.db")

    def attempt(index):
        try:
            reserve(instance, CITIES[index % 3])
            return True
        except QuotaExceeded:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(attempt, range(15)))

    assert results.count(True) == 5

    assert instance.snapshot(
        "izmir", now=NOW
    ).global_used == 5
