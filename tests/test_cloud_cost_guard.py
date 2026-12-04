"""Offline security tests for CITYMIND Cost Guard."""

import importlib.util
from pathlib import Path

import pytest

SCRIPTS = (
    Path(__file__).resolve().parents[1]
    / "scripts"
)

@pytest.fixture
def guard(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))

    spec = importlib.util.spec_from_file_location(
        "cloud_cost_guard",
        SCRIPTS / "cloud_cost_guard.py"
    )

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module

@pytest.mark.parametrize(
    "used,expected",
    [
        (0, "PASS"),
        (49.99, "PASS"),
        (50, "WARNING"),
        (74.99, "WARNING"),
        (75, "BLOCK"),
        (100, "BLOCK"),
        (150, "BLOCK"),
    ],
)
def test_quota_thresholds(guard, used, expected):
    status, ratio = guard.quota_status(used, 100)

    assert status == expected
    assert ratio == pytest.approx(used / 100)

@pytest.mark.parametrize(
    "invalid",
    [
        None,
        True,
        False,
        -1,
        "10",
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_usage_rejected(guard, invalid):
    with pytest.raises(ValueError):
        guard.quota_status(invalid, 100)

@pytest.mark.parametrize(
    "limit",
    [0, -1, None, float("inf")]
)
def test_invalid_limit_rejected(guard, limit):
    with pytest.raises(ValueError):
        guard.quota_status(10, limit)

def test_warning_denies_demo(guard):
    audit = guard.CostGuard()

    audit.record("Synthetic warning", "WARNING")

    report = audit.report()

    assert report["status"] == "WARNING"
    assert report["demo_allowed"] is False

def test_block_denies_demo(guard):
    audit = guard.CostGuard()

    audit.record("Synthetic risk", "BLOCK")

    report = audit.report()

    assert report["status"] == "BLOCK"
    assert report["demo_allowed"] is False

def test_unknown_inventory_blocked(guard, monkeypatch):
    audit = guard.CostGuard()

    resources = [
        {
            "group": group,
            "name": name,
            "type": resource_type,
        }
        for group, name, resource_type
        in guard.EXPECTED_RESOURCES
    ]

    resources.append({
        "group": "unexpected-group",
        "name": "unexpected-resource",
        "type": "microsoft.compute/virtualmachines",
    })

    monkeypatch.setattr(
        audit, "query",
        lambda *args: resources
    )

    audit.audit_inventory()

    assert audit.checks[0]["status"] == "BLOCK"
    assert audit.checks[0]["unexpected_count"] == 1

def test_missing_resource_blocked(guard, monkeypatch):
    audit = guard.CostGuard()

    monkeypatch.setattr(
        audit, "query",
        lambda *args: []
    )

    audit.audit_inventory()

    assert audit.checks[0]["status"] == "BLOCK"
    assert audit.checks[0]["missing_count"] == len(
        guard.EXPECTED_RESOURCES
    )

@pytest.mark.parametrize(
    "amount,expected",
    [(0, "PASS"), (0.01, "BLOCK"), (1, "BLOCK")]
)
def test_reported_spend(guard, monkeypatch, amount, expected):
    audit = guard.CostGuard()

    data = {
        "amount": 1,
        "timeGrain": "Monthly",
        "currentSpend": {
            "amount": amount,
            "unit": "EUR",
        },
        "notifications": {},
    }

    monkeypatch.setattr(
        audit, "query", lambda *args: data
    )

    audit.audit_budget()

    spend = next(
        item for item in audit.checks
        if item["check"] == "Reported spend"
    )

    assert spend["status"] == expected

def test_query_failure_is_blocked(guard, monkeypatch):
    audit = guard.CostGuard()

    def broken_query(*args):
        raise TimeoutError("Synthetic timeout")

    monkeypatch.setattr(
        guard, "azure_query", broken_query
    )

    report = audit.run()

    assert report["status"] == "BLOCK"
    assert report["demo_allowed"] is False
    assert report["checks"][0]["error_type"] == (
        "TimeoutError"
    )

def test_monthly_quota_integration(guard, monkeypatch):
    audit = guard.CostGuard()

    data = {
        "cpu_seconds": 2610,
        "memory_seconds": 5220,
        "requests": 1410,
        "start": "2026-12-01T00:00:00Z",
        "end": "2026-12-04T08:50:00Z",
    }

    monkeypatch.setattr(
        guard, "collect_monthly_usage",
        lambda query: data
    )

    audit.audit_monthly_quota()

    assert len(audit.checks) == 3

    assert all(
        item["status"] == "PASS"
        for item in audit.checks
    )

    assert audit.checks[0]["percent"] == 1.45
    assert audit.checks[1]["percent"] == 1.45
    assert audit.checks[2]["percent"] == 0.0705

    assert all(
        item["billing_verified"] is False
        for item in audit.checks
    )

def test_high_monthly_usage_blocked(guard, monkeypatch):
    audit = guard.CostGuard()

    data = {
        "cpu_seconds": 135000,
        "memory_seconds": 270000,
        "requests": 1500000,
        "start": "2026-12-01T00:00:00Z",
        "end": "2026-12-04T08:50:00Z",
    }

    monkeypatch.setattr(
        guard, "collect_monthly_usage",
        lambda query: data
    )

    audit.audit_monthly_quota()

    assert len(audit.checks) == 3

    assert all(
        item["status"] == "BLOCK"
        for item in audit.checks
    )

    assert audit.report()["demo_allowed"] is False

def test_pending_protections_deny_demo(guard, monkeypatch):
    audit = guard.CostGuard()

    methods = [
        "audit_subscription",
        "audit_budget",
        "audit_inventory",
        "audit_registry",
        "audit_other_projects",
        "audit_health",
        "audit_monthly_quota",
        "audit_billing_evidence",
    ]

    for method in methods:
        monkeypatch.setattr(
            audit, method,
            lambda: None
        )

    report = audit.run()

    assert report["blocked"] == 2
    assert report["demo_allowed"] is False
    assert report["status"] == "BLOCK"


@pytest.mark.parametrize(
    "status,cost,percent",
    [
        ("PASS", 0, 1.555903),
        ("WARNING", 0, 50),
        ("BLOCK", 0, 75),
        ("BLOCK", 0.01, 1.555903),
    ],
)
def test_billing_evidence_integration(
    guard, monkeypatch, status, cost, percent
):
    audit = guard.CostGuard()

    evidence = {
        "status": status,
        "records": 7,
        "currency": "EUR",
        "reported_cost_eur": cost,
        "positive_cost_records": int(cost > 0),
        "unexpected_meters": 0,
        "nonzero_price_records": 0,
        "acr_unit_days": percent * 31 / 100,
        "acr_monthly_limit": 31,
        "acr_percent": percent,
        "search_free_hours": 75,
        "latest_usage_date": "2026-12-04",
        "evidence_age_days": 0,
        "reasons": [],
    }

    monkeypatch.setattr(
        guard,
        "collect_billing_evidence",
        lambda query, subscription: evidence,
    )

    audit.audit_billing_evidence()

    result = audit.checks[0]

    assert result["status"] == status
    assert result["reported_cost_eur"] == cost
    assert result["billing_complete"] is False
    assert result["entitlement_verified"] is False

    if status != "PASS":
        assert audit.report()["demo_allowed"] is False


def test_billing_api_failure_is_blocked(
    guard, monkeypatch
):
    audit = guard.CostGuard()

    methods = [
        "audit_subscription",
        "audit_budget",
        "audit_inventory",
        "audit_registry",
        "audit_other_projects",
        "audit_health",
        "audit_monthly_quota",
    ]

    for method in methods:
        monkeypatch.setattr(
            audit, method, lambda: None
        )

    def broken_billing(*args):
        raise TimeoutError("Synthetic billing timeout")

    monkeypatch.setattr(
        guard,
        "collect_billing_evidence",
        broken_billing,
    )

    report = audit.run()

    assert report["status"] == "BLOCK"
    assert report["demo_allowed"] is False
    assert report["blocked"] == 3

    assert any(
        item.get("error_type") == "TimeoutError"
        for item in report["checks"]
    )
