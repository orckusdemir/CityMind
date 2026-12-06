"""Explicit, temporary offline city activation.

Activation does not grant network access, data usage
permissions or live provider authorization.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from threading import RLock

from citymind.city_registry import get_city_config
from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
    validate_data_usage,
)


MIN_ACTIVATION_MINUTES = 120
MAX_ACTIVATION_MINUTES = 1440


class ActivationStatus(str, Enum):
    CORE = "core"
    INACTIVE = "inactive"
    ACTIVE = "active"
    EXPIRED = "expired"


class CityActivationError(ValueError):
    """Invalid city activation operation."""


def _utc(value: datetime) -> datetime:
    if (
        type(value) is not datetime
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise CityActivationError(
            "Timezone-aware timestamp required"
        )

    return value.astimezone(timezone.utc)


def _validate_duration(minutes: int) -> None:
    if (
        type(minutes) is not int
        or not MIN_ACTIVATION_MINUTES
        <= minutes <= MAX_ACTIVATION_MINUTES
    ):
        raise CityActivationError(
            "Invalid activation duration"
        )


@dataclass(frozen=True, slots=True)
class CityActivationSession:
    city_id: str
    activated_at: datetime
    expires_at: datetime

    def __post_init__(self):
        config = get_city_config(self.city_id)

        if not config.activation_required:
            raise CityActivationError(
                "Core city does not require activation"
            )

        start = _utc(self.activated_at)
        end = _utc(self.expires_at)

        duration = end - start

        if not (
            timedelta(minutes=MIN_ACTIVATION_MINUTES)
            <= duration
            <= timedelta(minutes=MAX_ACTIVATION_MINUTES)
        ):
            raise CityActivationError(
                "Invalid session duration"
            )

        object.__setattr__(self, "activated_at", start)
        object.__setattr__(self, "expires_at", end)

    def status_at(self, now: datetime) -> ActivationStatus:
        now = _utc(now)

        if now < self.activated_at:
            raise CityActivationError(
                "Assessment precedes activation"
            )

        if now >= self.expires_at:
            return ActivationStatus.EXPIRED

        return ActivationStatus.ACTIVE

    @property
    def network_authorized(self) -> bool:
        return False

    @property
    def live_activation_allowed(self) -> bool:
        return False

    @property
    def automatic_renewal_allowed(self) -> bool:
        return False

    @property
    def operational_use_authorized(self) -> bool:
        return False


class CityActivationManager:
    """Process-local activation state for synthetic tests."""

    def __init__(
        self,
        *,
        origin: DataOrigin,
        purpose: DataUsagePurpose,
    ):
        config = get_city_config("izmir")

        validate_data_usage(
            config.provider_id,
            origin=origin,
            purpose=purpose,
        )

        self._origin = origin
        self._purpose = purpose
        self._sessions = {}
        self._lock = RLock()
        self._last_seen = None

    def _validate_policy(self, city_id: str):
        config = get_city_config(city_id)

        validate_data_usage(
            config.provider_id,
            origin=self._origin,
            purpose=self._purpose,
        )

        return config

    def _validate_clock(self, now: datetime) -> datetime:
        now = _utc(now)

        if (
            self._last_seen is not None
            and now < self._last_seen
        ):
            raise CityActivationError(
                "Activation clock moved backwards"
            )

        self._last_seen = now
        return now

    def status(
        self,
        city_id: str,
        *,
        now: datetime,
    ) -> ActivationStatus:

        config = self._validate_policy(city_id)

        with self._lock:
            now = self._validate_clock(now)

            if config.is_core:
                return ActivationStatus.CORE

            session = self._sessions.get(city_id)

            if session is None:
                return ActivationStatus.INACTIVE

            return session.status_at(now)

    def activate(
        self,
        city_id: str,
        *,
        now: datetime,
        duration_minutes: int,
        explicit_request: bool,
    ) -> CityActivationSession:

        config = self._validate_policy(city_id)

        if explicit_request is not True:
            raise CityActivationError(
                "Explicit activation request required"
            )

        if not config.activation_required:
            raise CityActivationError(
                "Core city does not require activation"
            )

        _validate_duration(duration_minutes)

        with self._lock:
            now = self._validate_clock(now)

            current = self._sessions.get(city_id)

            if (
                current is not None
                and current.status_at(now)
                is ActivationStatus.ACTIVE
            ):
                raise CityActivationError(
                    "City already active"
                )

            try:
                expires_at = now + timedelta(
                    minutes=duration_minutes
                )
            except OverflowError:
                raise CityActivationError(
                    "Activation expiry out of range"
                ) from None

            session = CityActivationSession(
                city_id=city_id,
                activated_at=now,
                expires_at=expires_at,
            )

            self._sessions[city_id] = session

            return session

    def deactivate(
        self,
        city_id: str,
        *,
        now: datetime,
        explicit_request: bool,
    ) -> ActivationStatus:

        config = self._validate_policy(city_id)

        if explicit_request is not True:
            raise CityActivationError(
                "Explicit deactivation request required"
            )

        if config.is_core:
            raise CityActivationError(
                "Core city cannot be deactivated"
            )

        with self._lock:
            self._validate_clock(now)
            self._sessions.pop(city_id, None)

            return ActivationStatus.INACTIVE

    def offline_processing_allowed(
        self,
        city_id: str,
        *,
        now: datetime,
    ) -> bool:

        return self.status(
            city_id,
            now=now,
        ) in (
            ActivationStatus.CORE,
            ActivationStatus.ACTIVE,
        )
