"""Offline city activation lifecycle tests."""

from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor

import pytest

from citymind.city_activation import (
    ActivationStatus,
    CityActivationError,
    CityActivationManager,
    CityActivationSession,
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

OPTIONAL = ("vienna", "barcelona")


def manager():
    return CityActivationManager(
        origin=DataOrigin.SYNTHETIC_FIXTURE,
        purpose=DataUsagePurpose.OFFLINE_TEST,
    )


def activate(instance, city="vienna", **changes):
    arguments = {
        "now": NOW,
        "duration_minutes": 120,
        "explicit_request": True,
    }

    arguments.update(changes)

    return instance.activate(city, **arguments)


def test_core_city():
    instance = manager()

    assert instance.status(
        "izmir", now=NOW
    ) is ActivationStatus.CORE

    assert instance.offline_processing_allowed(
        "izmir", now=NOW
    )


@pytest.mark.parametrize("city", OPTIONAL)
def test_default_inactive(city):
    instance = manager()

    assert instance.status(
        city, now=NOW
    ) is ActivationStatus.INACTIVE

    assert not instance.offline_processing_allowed(
        city, now=NOW
    )


@pytest.mark.parametrize("city", OPTIONAL)
def test_explicit_activation(city):
    instance = manager()
    session = activate(instance, city)

    assert session.city_id == city
    assert session.activated_at == NOW
    assert session.expires_at == (
        NOW + timedelta(minutes=120)
    )

    assert instance.status(
        city, now=NOW
    ) is ActivationStatus.ACTIVE

    assert instance.offline_processing_allowed(
        city, now=NOW
    )


@pytest.mark.parametrize("city", OPTIONAL)
def test_expiry_boundary(city):
    instance = manager()
    session = activate(instance, city)

    assert instance.status(
        city,
        now=session.expires_at - timedelta(seconds=1),
    ) is ActivationStatus.ACTIVE

    assert instance.status(
        city,
        now=session.expires_at,
    ) is ActivationStatus.EXPIRED

    assert not instance.offline_processing_allowed(
        city,
        now=session.expires_at,
    )


@pytest.mark.parametrize(
    "duration",
    [0, -1, 1, 119, 1441, True, False, 120.0, "120", None],
)
def test_invalid_duration(duration):
    with pytest.raises(CityActivationError):
        activate(
            manager(),
            duration_minutes=duration,
        )


@pytest.mark.parametrize("duration", [120, 121, 1440])
def test_valid_duration(duration):
    session = activate(
        manager(),
        duration_minutes=duration,
    )

    assert session.expires_at - NOW == timedelta(
        minutes=duration
    )


@pytest.mark.parametrize(
    "explicit",
    [False, None, 1, "true"],
)
def test_explicit_request_required(explicit):
    with pytest.raises(CityActivationError):
        activate(
            manager(),
            explicit_request=explicit,
        )


def test_core_activation_rejected():
    with pytest.raises(CityActivationError):
        activate(manager(), "izmir")


def test_core_deactivation_rejected():
    with pytest.raises(CityActivationError):
        manager().deactivate(
            "izmir",
            now=NOW,
            explicit_request=True,
        )


@pytest.mark.parametrize("city", OPTIONAL)
def test_manual_deactivation(city):
    instance = manager()
    activate(instance, city)

    assert instance.deactivate(
        city,
        now=NOW,
        explicit_request=True,
    ) is ActivationStatus.INACTIVE

    assert not instance.offline_processing_allowed(
        city, now=NOW
    )


def test_deactivation_requires_request():
    instance = manager()
    activate(instance)

    with pytest.raises(CityActivationError):
        instance.deactivate(
            "vienna",
            now=NOW,
            explicit_request=False,
        )

    assert instance.status(
        "vienna", now=NOW
    ) is ActivationStatus.ACTIVE


def test_duplicate_activation_rejected():
    instance = manager()
    activate(instance)

    with pytest.raises(CityActivationError):
        activate(instance)


def test_explicit_reactivation_after_expiry():
    instance = manager()
    first = activate(instance)

    second = activate(
        instance,
        now=first.expires_at,
    )

    assert second.activated_at == first.expires_at
    assert second.expires_at > first.expires_at


def test_independent_city_sessions():
    instance = manager()
    activate(instance, "vienna")

    assert instance.status(
        "barcelona", now=NOW
    ) is ActivationStatus.INACTIVE

    activate(instance, "barcelona")

    instance.deactivate(
        "vienna",
        now=NOW,
        explicit_request=True,
    )

    assert instance.status(
        "barcelona", now=NOW
    ) is ActivationStatus.ACTIVE


def test_new_manager_does_not_restore_sessions():
    first = manager()
    activate(first)

    second = manager()

    assert second.status(
        "vienna", now=NOW
    ) is ActivationStatus.INACTIVE


def test_clock_rollback_rejected():
    instance = manager()
    session = activate(instance)

    instance.status(
        "vienna",
        now=session.expires_at,
    )

    with pytest.raises(CityActivationError):
        instance.status("vienna", now=NOW)


def test_naive_timestamp_rejected():
    with pytest.raises(CityActivationError):
        activate(
            manager(),
            now=NOW.replace(tzinfo=None),
        )


def test_timezone_normalization():
    local = NOW.astimezone(
        timezone(timedelta(hours=3))
    )

    session = activate(manager(), now=local)

    assert session.activated_at == NOW
    assert session.activated_at.tzinfo is timezone.utc


@pytest.mark.parametrize(
    "city",
    ["istanbul", "", "VIENNA", "../vienna"],
)
def test_unknown_city_rejected(city):
    with pytest.raises(ValueError):
        activate(manager(), city)


@pytest.mark.parametrize(
    "origin",
    [DataOrigin.REAL_PROVIDER, DataOrigin.UNKNOWN],
)
def test_real_or_unknown_origin_blocked(origin):
    with pytest.raises(LicensePolicyViolation):
        CityActivationManager(
            origin=origin,
            purpose=DataUsagePurpose.OFFLINE_TEST,
        )


@pytest.mark.parametrize(
    "purpose",
    [
        purpose for purpose in DataUsagePurpose
        if purpose is not DataUsagePurpose.OFFLINE_TEST
    ],
)
def test_operational_purpose_blocked(purpose):
    with pytest.raises(LicensePolicyViolation):
        CityActivationManager(
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose=purpose,
        )


@pytest.mark.parametrize("city", OPTIONAL)
def test_activation_does_not_grant_permissions(city):
    session = activate(manager(), city)

    assert session.network_authorized is False
    assert session.live_activation_allowed is False
    assert session.automatic_renewal_allowed is False
    assert session.operational_use_authorized is False


def test_session_immutable():
    session = activate(manager())

    with pytest.raises(FrozenInstanceError):
        session.city_id = "barcelona"


def test_invalid_session_duration():
    with pytest.raises(CityActivationError):
        CityActivationSession(
            city_id="vienna",
            activated_at=NOW,
            expires_at=NOW + timedelta(minutes=119),
        )


def test_concurrent_duplicate_activation():
    instance = manager()

    def attempt(_):
        try:
            activate(instance)
            return True
        except CityActivationError:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(attempt, range(8)))

    assert results.count(True) == 1
    assert results.count(False) == 7
