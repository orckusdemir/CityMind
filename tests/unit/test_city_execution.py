"""Integrated offline multi-city execution tests."""

from datetime import timedelta

import pytest

from citymind.city_activation import CityActivationManager
from citymind.city_quota import (
    CityQuotaManager,
    QuotaLimits,
    QuotaError,
)
from citymind.city_execution import (
    CityExecutionInput,
    ExecutionStatus,
    ExecutionReason,
    MultiCityExecutionManager,
)
from citymind.ingestion.provider_interface import ProviderId
from citymind.ingestion.provider_router import ProviderRouter
from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
)

from test_provider_router import (
    NOW,
    PAYLOADS,
    make_request,
)


POLICY = {
    "origin": DataOrigin.SYNTHETIC_FIXTURE,
    "purpose": DataUsagePurpose.OFFLINE_TEST,
}

LIMITS = QuotaLimits(
    global_daily=10,
    izmir_daily=5,
    vienna_daily=5,
    barcelona_daily=5,
)


def setup(tmp_path, *, limits=LIMITS, active=()):
    activation = CityActivationManager(**POLICY)

    for city in active:
        activation.activate(
            city,
            now=NOW,
            duration_minutes=120,
            explicit_request=True,
        )

    quota = CityQuotaManager(
        tmp_path / "quota.db",
        limits=limits,
        **POLICY,
    )

    execution = MultiCityExecutionManager(
        activation=activation,
        quota=quota,
    )

    return execution, activation, quota


def item(provider, *, empty=False, now=NOW):
    return CityExecutionInput(
        request=make_request(provider, now=now),
        payload=PAYLOADS[provider](empty=empty),
    )


def all_inputs():
    return tuple(
        item(provider)
        for provider in ProviderId
    )


def by_city(report, city):
    return next(
        outcome
        for outcome in report.outcomes
        if outcome.city_id == city
    )


def test_default_core_only(tmp_path):
    execution, _, quota = setup(tmp_path)

    report = execution.execute(all_inputs(), now=NOW)

    assert report.core_available
    assert report.status is ExecutionStatus.DEGRADED
    assert report.successful_cities == ("izmir",)
    assert report.unavailable_cities == (
        "vienna", "barcelona",
    )
    assert report.reserved_units == 1

    assert quota.snapshot(
        "izmir", now=NOW
    ).global_used == 1


def test_all_cities_active(tmp_path):
    execution, _, quota = setup(
        tmp_path,
        active=("vienna", "barcelona"),
    )

    report = execution.execute(all_inputs(), now=NOW)

    assert report.core_available
    assert report.reserved_units == 3

    for outcome in report.outcomes:
        assert outcome.assessment is not None
        assert outcome.quota_reserved
        assert outcome.assessment.city_id == outcome.city_id

    assert quota.snapshot(
        "izmir", now=NOW
    ).global_used == 3

    assert not by_city(
        report, "vienna"
    ).assessment.result.normalized_observations

    assert not by_city(
        report, "barcelona"
    ).assessment.result.normalized_observations


@pytest.mark.parametrize(
    "city,provider",
    [
        ("vienna", ProviderId.VIENNA),
        ("barcelona", ProviderId.BARCELONA),
    ],
)
def test_optional_inactive_no_reservation(
    tmp_path, city, provider,
):
    execution, _, quota = setup(tmp_path)

    report = execution.execute(
        (item(ProviderId.IZMIR), item(provider)),
        now=NOW,
    )

    outcome = by_city(report, city)

    assert outcome.status is ExecutionStatus.SKIPPED
    assert outcome.reason is ExecutionReason.CITY_INACTIVE
    assert not outcome.quota_reserved
    assert outcome.assessment is None
    assert quota.snapshot(city, now=NOW).city_used == 0


def test_expired_city_skipped(tmp_path):
    execution, _, quota = setup(
        tmp_path, active=("vienna",),
    )

    later = NOW + timedelta(minutes=120)

    report = execution.execute(
        (
            item(ProviderId.IZMIR, now=later),
            item(ProviderId.VIENNA, now=later),
        ),
        now=later,
    )

    outcome = by_city(report, "vienna")

    assert outcome.reason is ExecutionReason.CITY_EXPIRED
    assert not outcome.quota_reserved
    assert quota.snapshot(
        "vienna", now=later
    ).city_used == 0


def test_global_quota_core_priority(tmp_path):
    execution, _, quota = setup(
        tmp_path,
        active=("vienna", "barcelona"),
        limits=QuotaLimits(
            global_daily=1,
            izmir_daily=1,
            vienna_daily=1,
            barcelona_daily=1,
        ),
    )

    report = execution.execute(
        tuple(reversed(all_inputs())),
        now=NOW,
    )

    assert report.core_available
    assert report.reserved_units == 1
    assert report.outcomes[0].city_id == "izmir"

    for city in ("vienna", "barcelona"):
        outcome = by_city(report, city)
        assert outcome.reason is ExecutionReason.QUOTA_EXHAUSTED
        assert not outcome.quota_reserved


def test_city_quota_does_not_block_other_city(tmp_path):
    execution, _, _ = setup(
        tmp_path,
        active=("vienna", "barcelona"),
        limits=QuotaLimits(
            global_daily=5,
            izmir_daily=2,
            vienna_daily=0,
            barcelona_daily=2,
        ),
    )

    report = execution.execute(all_inputs(), now=NOW)

    assert report.core_available
    assert report.reserved_units == 2

    assert by_city(
        report, "vienna"
    ).reason is ExecutionReason.QUOTA_EXHAUSTED

    assert by_city(
        report, "barcelona"
    ).assessment is not None


def test_quota_storage_failure_blocks_processing(
    tmp_path, monkeypatch,
):
    execution, _, _ = setup(
        tmp_path, active=("vienna", "barcelona"),
    )

    def unavailable(*args, **kwargs):
        raise QuotaError("Sensitive internal detail")

    calls = []

    def process(*args, **kwargs):
        calls.append(True)
        raise AssertionError("Router must not run")

    monkeypatch.setattr(
        CityQuotaManager, "reserve", unavailable,
    )
    monkeypatch.setattr(
        ProviderRouter, "process_payload", process,
    )

    report = execution.execute(all_inputs(), now=NOW)

    assert not calls
    assert not report.core_available
    assert report.reserved_units == 0
    assert report.status is ExecutionStatus.FAILED

    assert all(
        outcome.reason is ExecutionReason.QUOTA_UNAVAILABLE
        for outcome in report.outcomes
    )

    assert "Sensitive internal detail" not in repr(report)


def test_optional_provider_failure_isolated(tmp_path):
    execution, _, quota = setup(
        tmp_path, active=("vienna", "barcelona"),
    )

    invalid = CityExecutionInput(
        request=make_request(ProviderId.VIENNA),
        payload=b"invalid CSV",
    )

    report = execution.execute(
        (
            item(ProviderId.IZMIR),
            invalid,
            item(ProviderId.BARCELONA),
        ),
        now=NOW,
    )

    failed = by_city(report, "vienna")

    assert failed.status is ExecutionStatus.FAILED
    assert failed.reason is ExecutionReason.PROVIDER_FAILURE
    assert failed.assessment is None
    assert failed.quota_reserved

    assert report.core_available
    assert by_city(
        report, "barcelona"
    ).assessment is not None

    assert quota.snapshot(
        "vienna", now=NOW
    ).city_used == 1


def test_core_failure_not_hidden(tmp_path):
    execution, _, _ = setup(
        tmp_path, active=("vienna",),
    )

    report = execution.execute(
        (item(ProviderId.VIENNA),),
        now=NOW,
    )

    assert not report.core_available
    assert report.status is ExecutionStatus.FAILED

    assert by_city(
        report, "izmir"
    ).reason is ExecutionReason.PAYLOAD_UNAVAILABLE

    assert by_city(
        report, "vienna"
    ).assessment is not None


def test_empty_core_is_not_available(tmp_path):
    execution, _, _ = setup(tmp_path)

    report = execution.execute(
        (item(ProviderId.IZMIR, empty=True),),
        now=NOW,
    )

    core = by_city(report, "izmir")

    assert core.status is ExecutionStatus.DEGRADED
    assert core.reason is ExecutionReason.QUALITY_ISSUES
    assert core.assessment is not None
    assert not report.core_available
    assert report.status is ExecutionStatus.FAILED


def test_duplicate_input_rejected_before_reservation(tmp_path):
    execution, _, quota = setup(tmp_path)

    core = item(ProviderId.IZMIR)

    with pytest.raises(ValueError):
        execution.execute((core, core), now=NOW)

    assert quota.snapshot(
        "izmir", now=NOW
    ).global_used == 0


def test_request_time_mismatch(tmp_path):
    execution, _, quota = setup(tmp_path)

    report = execution.execute(
        (item(ProviderId.IZMIR),),
        now=NOW + timedelta(seconds=1),
    )

    assert by_city(
        report, "izmir"
    ).reason is ExecutionReason.INVALID_REQUEST

    assert report.reserved_units == 0


def test_missing_requested_date(tmp_path):
    execution, _, _ = setup(tmp_path)

    invalid = CityExecutionInput(
        request=make_request(
            ProviderId.IZMIR,
            requested_date=None,
        ),
        payload=[],
    )

    report = execution.execute((invalid,), now=NOW)

    assert by_city(
        report, "izmir"
    ).reason is ExecutionReason.INVALID_REQUEST

    assert report.reserved_units == 0


def test_unexpected_provider_error_isolated(
    tmp_path, monkeypatch,
):
    execution, _, _ = setup(
        tmp_path, active=("vienna",),
    )

    original = ProviderRouter.process_payload

    def process(self, payload, *, request):
        if request.provider_id is ProviderId.VIENNA:
            raise RuntimeError("Private internal detail")

        return original(
            self, payload, request=request,
        )

    monkeypatch.setattr(
        ProviderRouter, "process_payload", process,
    )

    report = execution.execute(all_inputs(), now=NOW)

    assert report.core_available

    assert by_city(
        report, "vienna"
    ).reason is ExecutionReason.INTERNAL_ERROR

    assert "Private internal detail" not in repr(report)


def test_no_operational_permissions(tmp_path):
    execution, _, _ = setup(
        tmp_path, active=("vienna", "barcelona"),
    )

    report = execution.execute(all_inputs(), now=NOW)

    assert report.network_authorized is False
    assert report.operational_use_authorized is False
    assert report.paid_fallback_allowed is False

    for outcome in report.outcomes:
        assert outcome.network_authorized is False
        assert outcome.operational_use_authorized is False
        assert outcome.assessment.live_alert_allowed is False
        assert outcome.assessment.persistence_allowed is False
        assert outcome.assessment.redistribution_allowed is False


def test_no_automatic_activation(tmp_path):
    execution, activation, _ = setup(tmp_path)

    execution.execute(all_inputs(), now=NOW)

    assert not activation.offline_processing_allowed(
        "vienna", now=NOW,
    )

    assert not activation.offline_processing_allowed(
        "barcelona", now=NOW,
    )


def test_naive_execution_time_rejected(tmp_path):
    execution, _, _ = setup(tmp_path)

    with pytest.raises(ValueError):
        execution.execute(
            all_inputs(),
            now=NOW.replace(tzinfo=None),
        )


def test_invalid_input_container(tmp_path):
    execution, _, _ = setup(tmp_path)

    with pytest.raises(TypeError):
        execution.execute(
            list(all_inputs()),
            now=NOW,
        )
