"""Final offline multi-city end-to-end verification."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from citymind.dashboard.multi_city import (
    OfflineDashboardDemo,
    city_catalog,
)
from citymind.ingestion.provider_interface import ProviderId
from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
    LicensePolicyViolation,
    validate_data_usage,
)


NOW = datetime(
    2026, 12, 6, 12, 0,
    tzinfo=timezone.utc,
)


@pytest.fixture
def demo():
    instance = OfflineDashboardDemo()

    try:
        yield instance
    finally:
        instance.close()


def assert_safe_result(result):

    assert result["mode"] == "synthetic_offline"

    for key in (
        "network_authorized",
        "operational_use_authorized",
        "historical_use_authorized",
        "persistence_allowed",
        "redistribution_allowed",
        "paid_fallback_allowed",
        "live_alert_created",
    ):
        assert result[key] is False

    for city in result["cities"]:
        assert city["live_alert_allowed"] is False
        assert city["exact_measurement_time_verified"] is False

    json.dumps(result, allow_nan=False)


def test_complete_city_lifecycle(demo):

    initial = demo.run(now=NOW)

    assert initial["core_available"] is True
    assert initial["reserved_units"] == 1

    assert_safe_result(initial)

    demo.activate("vienna", 120, now=NOW)
    demo.activate("barcelona", 120, now=NOW)

    active = demo.run(now=NOW)

    assert active["status"] == "success"
    assert active["reserved_units"] == 3

    assert_safe_result(active)

    demo.deactivate(
        "vienna",
        now=NOW + timedelta(minutes=30),
    )

    reduced = demo.run(
        now=NOW + timedelta(minutes=30)
    )

    assert reduced["core_available"] is True
    assert reduced["reserved_units"] == 2

    assert_safe_result(reduced)

    expired = demo.run(
        now=NOW + timedelta(minutes=120)
    )

    assert expired["core_available"] is True
    assert expired["reserved_units"] == 1

    assert_safe_result(expired)

    rows = demo.snapshot(
        now=NOW + timedelta(minutes=120)
    )

    assert rows[0]["city_used"] == 4
    assert rows[1]["city_used"] == 1
    assert rows[2]["city_used"] == 2

    assert all(
        row["global_used"] == 7
        for row in rows
    )


def test_global_quota_boundary(demo):

    demo.activate("vienna", 120, now=NOW)
    demo.activate("barcelona", 120, now=NOW)

    for _ in range(10):
        result = demo.run(now=NOW)

        assert result["status"] == "success"
        assert result["reserved_units"] == 3

        assert_safe_result(result)

    blocked = demo.run(now=NOW)

    assert blocked["status"] == "failed"
    assert blocked["reserved_units"] == 0

    assert_safe_result(blocked)

    rows = demo.snapshot(now=NOW)

    assert all(
        row["city_used"] == 10
        for row in rows
    )

    assert all(
        row["global_used"] == 30
        for row in rows
    )


def test_new_utc_day_quota(demo):

    for _ in range(10):
        demo.run(now=NOW)

    blocked = demo.run(now=NOW)

    assert blocked["reserved_units"] == 0

    next_day = NOW + timedelta(days=1)

    result = demo.run(now=next_day)

    assert result["core_available"] is True
    assert result["reserved_units"] == 1

    assert_safe_result(result)

    rows = demo.snapshot(now=next_day)

    assert rows[0]["global_used"] == 1


def test_catalog_does_not_grant_permissions():

    for city in city_catalog():

        for key in (
            "network_authorized",
            "license_verified",
            "live_alert_allowed",
            "persistence_allowed",
            "redistribution_allowed",
        ):
            assert city[key] is False


def test_invalid_city_activation(demo):

    with pytest.raises(ValueError):
        demo.activate(
            "unknown-city",
            120,
            now=NOW,
        )


def test_core_cannot_be_manually_activated(demo):

    with pytest.raises(ValueError):
        demo.activate(
            "izmir",
            120,
            now=NOW,
        )


@pytest.mark.parametrize(
    "city",
    ["vienna", "barcelona"],
)
@pytest.mark.parametrize(
    "duration",
    [0, 119, 1441, True, "120"],
)
def test_invalid_duration_blocked(
    demo,
    city,
    duration,
):

    with pytest.raises((ValueError, TypeError)):
        demo.activate(
            city,
            duration,
            now=NOW,
        )


def test_clock_rollback_blocked(demo):

    demo.snapshot(now=NOW)

    with pytest.raises((ValueError, RuntimeError)):
        demo.snapshot(
            now=NOW - timedelta(seconds=1)
        )


def test_result_mutation_cannot_change_state(demo):

    result = demo.run(now=NOW)

    result["network_authorized"] = True
    result["cities"].clear()

    next_result = demo.run(now=NOW)

    assert len(next_result["cities"]) == 3

    assert_safe_result(next_result)


def test_no_external_payload_input(demo):

    with pytest.raises(TypeError):
        demo.run(
            now=NOW,
            payload={"untrusted": True},
        )


@pytest.mark.parametrize("provider", list(ProviderId))
@pytest.mark.parametrize("origin", list(DataOrigin))
@pytest.mark.parametrize("purpose", list(DataUsagePurpose))
def test_final_license_policy(provider, origin, purpose):

    if (
        origin is DataOrigin.SYNTHETIC_FIXTURE
        and purpose is DataUsagePurpose.OFFLINE_TEST
    ):
        validate_data_usage(
            provider,
            origin=origin,
            purpose=purpose,
        )
    else:
        with pytest.raises(LicensePolicyViolation):
            validate_data_usage(
                provider,
                origin=origin,
                purpose=purpose,
            )


@pytest.mark.parametrize(
    "provider",
    ["vienna_municipality", "catalonia_xvpca"],
)
def test_optional_network_access_blocked(provider):

    from citymind.network.access import require_provider_access
    from citymind.network.errors import URLPolicyViolation

    with pytest.raises(URLPolicyViolation):
        require_provider_access(provider)


def test_multi_city_audit_metadata():

    from citymind.audit.metadata import sanitize_audit_metadata

    result = sanitize_audit_metadata({
        "tool_name": "get_city_information",
        "simulated": True,
        "status": "degraded",
        "raw_payload": "must-not-be-retained",
        "api_key": "must-not-be-retained",
    })

    assert result["tool_name"] == "get_city_information"
    assert result["simulated"] is True
    assert result["status"] == "degraded"
    assert "raw_payload" not in result
    assert "api_key" not in result


@pytest.mark.parametrize(
    "expected_status",
    ["success", "degraded", "failed"],
)
def test_multi_city_execution_audit(
    demo,
    monkeypatch,
    expected_status,
):

    import citymind.agents.multi_city as agent_module

    from citymind.audit.schemas import (
        AuditEventType,
        AuditOutcome,
    )

    events = []

    def capture(*args, **kwargs):
        events.append((args, kwargs))
        return True

    monkeypatch.setattr(
        agent_module,
        "record_audit_event",
        capture,
    )

    if expected_status == "success":
        demo.activate("vienna", 120, now=NOW)
        demo.activate("barcelona", 120, now=NOW)

    elif expected_status == "failed":
        for _ in range(10):
            demo.run(now=NOW)

    events.clear()

    result = demo.run(now=NOW)

    assert result["status"] == expected_status

    assert len(events) == 1

    args, kwargs = events[0]

    assert args[0] is AuditEventType.AGENT_EXECUTION_RESULT

    assert args[2] is (
        AuditOutcome.FAILURE
        if expected_status == "failed"
        else AuditOutcome.SUCCESS
    )

    assert kwargs["metadata"] == {
        "simulated": True,
        "status": expected_status,
    }

    assert kwargs["correlation_id"]

    assert_safe_result(result)
