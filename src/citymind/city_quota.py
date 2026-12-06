"""Persistent offline city quota accounting.

Only synthetic operation counters are stored.
No provider payloads or credentials are persisted.
Reservations do not authorize network access.
"""

import sqlite3

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from citymind.city_registry import get_city_config
from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
    validate_data_usage,
)


class QuotaError(RuntimeError):
    """Quota operation denied."""


class QuotaExceeded(QuotaError):
    """Configured quota exhausted."""


def _validate_limit(value):
    if type(value) is not int or not 0 <= value <= 1_000_000:
        raise ValueError("Invalid quota limit")


def _utc_day(now):
    if (
        type(now) is not datetime
        or now.tzinfo is None
        or now.utcoffset() is None
    ):
        raise ValueError("Timezone-aware timestamp required")

    return now.astimezone(timezone.utc).date().isoformat()


@dataclass(frozen=True, slots=True)
class QuotaLimits:
    global_daily: int = 0
    izmir_daily: int = 0
    vienna_daily: int = 0
    barcelona_daily: int = 0

    def __post_init__(self):
        for value in (
            self.global_daily,
            self.izmir_daily,
            self.vienna_daily,
            self.barcelona_daily,
        ):
            _validate_limit(value)

    def for_city(self, city_id):
        get_city_config(city_id)

        return {
            "izmir": self.izmir_daily,
            "vienna": self.vienna_daily,
            "barcelona": self.barcelona_daily,
        }[city_id]


@dataclass(frozen=True, slots=True)
class QuotaSnapshot:
    day: str
    city_id: str
    city_used: int
    global_used: int
    city_limit: int
    global_limit: int

    @property
    def city_remaining(self):
        return max(0, self.city_limit - self.city_used)

    @property
    def global_remaining(self):
        return max(0, self.global_limit - self.global_used)

    @property
    def available(self):
        return min(
            self.city_remaining,
            self.global_remaining,
        )

    @property
    def network_authorized(self):
        return False

    @property
    def paid_fallback_allowed(self):
        return False


class CityQuotaManager:
    """Persistent, conservative synthetic operation quota."""

    def __init__(
        self,
        db_path: Path,
        *,
        limits: QuotaLimits,
        origin: DataOrigin,
        purpose: DataUsagePurpose,
    ):
        validate_data_usage(
            get_city_config("izmir").provider_id,
            origin=origin,
            purpose=purpose,
        )

        if type(limits) is not QuotaLimits:
            raise TypeError("Invalid quota configuration")

        self._limits = QuotaLimits(
            global_daily=limits.global_daily,
            izmir_daily=limits.izmir_daily,
            vienna_daily=limits.vienna_daily,
            barcelona_daily=limits.barcelona_daily,
        )

        if not isinstance(db_path, Path):
            raise TypeError("Database path required")

        self._path = db_path.resolve()
        self._origin = origin
        self._purpose = purpose

        with self._transaction() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS city_quota_usage (
                    day TEXT NOT NULL,
                    city_id TEXT NOT NULL CHECK (
                        city_id IN (
                            'izmir', 'vienna', 'barcelona'
                        )
                    ),
                    used INTEGER NOT NULL CHECK (
                        typeof(used) = 'integer'
                        AND used >= 0
                        AND used <= 1000000
                    ),
                    PRIMARY KEY (day, city_id)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS city_quota_clock (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    last_day TEXT NOT NULL
                )
            """)

    @contextmanager
    def _transaction(self):
        try:
            with closing(
                sqlite3.connect(
                    self._path,
                    timeout=5.0,
                )
            ) as connection:
                with connection:
                    connection.execute("BEGIN IMMEDIATE")
                    yield connection

        except sqlite3.Error:
            raise QuotaError(
                "Quota storage unavailable"
            ) from None

    def _validate_policy(self, city_id):
        config = get_city_config(city_id)

        validate_data_usage(
            config.provider_id,
            origin=self._origin,
            purpose=self._purpose,
        )

    def _validate_day(self, connection, day):
        row = connection.execute("""
            SELECT last_day
            FROM city_quota_clock
            WHERE id = 1
        """).fetchone()

        if row is not None and day < row[0]:
            raise QuotaError("Quota calendar moved backwards")

        connection.execute("""
            INSERT INTO city_quota_clock (id, last_day)
            VALUES (1, ?)
            ON CONFLICT(id) DO UPDATE SET
                last_day = excluded.last_day
        """, (day,))

    def _snapshot(self, connection, city_id, day):
        rows = connection.execute("""
            SELECT city_id, used
            FROM city_quota_usage
            WHERE day = ?
        """, (day,)).fetchall()

        counts = {}

        for stored_city, used in rows:
            get_city_config(stored_city)
            _validate_limit(used)
            counts[stored_city] = used

        return QuotaSnapshot(
            day=day,
            city_id=city_id,
            city_used=counts.get(city_id, 0),
            global_used=sum(counts.values()),
            city_limit=self._limits.for_city(city_id),
            global_limit=self._limits.global_daily,
        )

    def snapshot(self, city_id, *, now):
        self._validate_policy(city_id)
        day = _utc_day(now)

        with self._transaction() as connection:
            self._validate_day(connection, day)

            return self._snapshot(
                connection, city_id, day
            )

    def reserve(
        self,
        city_id,
        *,
        now,
        units=1,
        estimated_cost_micros,
        paid_fallback,
    ):
        self._validate_policy(city_id)

        if type(units) is not int or not 1 <= units <= 1_000_000:
            raise ValueError("Invalid reservation units")

        if (
            type(estimated_cost_micros) is not int
            or estimated_cost_micros != 0
        ):
            raise QuotaError(
                "Nonzero or unknown cost blocked"
            )

        if paid_fallback is not False:
            raise QuotaError("Paid fallback blocked")

        day = _utc_day(now)

        with self._transaction() as connection:
            self._validate_day(connection, day)

            current = self._snapshot(
                connection, city_id, day
            )

            if units > current.available:
                raise QuotaExceeded(
                    "Daily operation quota exhausted"
                )

            connection.execute("""
                INSERT INTO city_quota_usage (
                    day, city_id, used
                )
                VALUES (?, ?, ?)
                ON CONFLICT(day, city_id) DO UPDATE SET
                    used = used + excluded.used
            """, (day, city_id, units))

            return self._snapshot(
                connection, city_id, day
            )
