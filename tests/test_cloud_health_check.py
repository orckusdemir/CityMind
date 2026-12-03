"""Offline tests for CITYMIND cloud health auditing."""

import importlib.util
import json
from pathlib import Path

import pytest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "cloud_health_check.py"
)


@pytest.fixture
def audit():
    spec = importlib.util.spec_from_file_location(
        "cloud_health_check", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def app_data():
    return {
        "state": "Succeeded",
        "status": "Stopped",
        "scale": {
            "minReplicas": 0,
            "maxReplicas": 1,
        },
        "ingress": {
            "external": False,
            "allowInsecure": False,
        },
        "resources": {
            "cpu": 0.5,
            "memory": "1Gi",
        },
    }


def failures(audit):
    return [
        item["check"]
        for item in audit.checks
        if item["status"] == "FAIL"
    ]


def test_valid_app(audit, monkeypatch):
    monkeypatch.setattr(
        audit, "azure_query",
        lambda *args: app_data()
    )

    audit.audit_app(audit.API, False, 0.5, "1Gi")

    assert len(audit.checks) == 8
    assert failures(audit) == []


def test_running_app_detected(audit, monkeypatch):
    data = app_data()
    data["status"] = "Running"

    monkeypatch.setattr(
        audit, "azure_query", lambda *args: data
    )

    audit.audit_app(audit.API, False, 0.5, "1Gi")

    assert failures(audit) == [
        f"{audit.API}: on-demand stopped"
    ]


def test_public_backend_detected(audit, monkeypatch):
    data = app_data()
    data["ingress"]["external"] = True

    monkeypatch.setattr(
        audit, "azure_query", lambda *args: data
    )

    audit.audit_app(audit.API, False, 0.5, "1Gi")

    assert failures(audit) == [
        f"{audit.API}: ingress policy"
    ]


def test_replica_cost_risk(audit, monkeypatch):
    data = app_data()
    data["scale"]["minReplicas"] = 1
    data["scale"]["maxReplicas"] = 5

    monkeypatch.setattr(
        audit, "azure_query", lambda *args: data
    )

    audit.audit_app(audit.API, False, 0.5, "1Gi")

    assert len(failures(audit)) == 2


def test_insecure_http_detected(audit, monkeypatch):
    data = app_data()
    data["ingress"]["allowInsecure"] = True

    monkeypatch.setattr(
        audit, "azure_query", lambda *args: data
    )

    audit.audit_app(audit.API, False, 0.5, "1Gi")

    assert failures(audit) == [
        f"{audit.API}: HTTPS policy"
    ]


def test_paid_profile_detected(audit, monkeypatch):
    data = {
        "state": "Succeeded",
        "profiles": [
            {"workloadProfileType": "Consumption"},
            {"workloadProfileType": "D4"},
        ],
        "logging": {
            "destination": None,
            "logAnalyticsConfiguration": None,
        },
    }

    monkeypatch.setattr(
        audit, "azure_query", lambda *args: data
    )

    audit.audit_environment()

    assert failures(audit) == [
        "Environment: consumption only"
    ]


def test_log_analytics_detected(audit, monkeypatch):
    data = {
        "state": "Succeeded",
        "profiles": [
            {"workloadProfileType": "Consumption"}
        ],
        "logging": {
            "destination": "log-analytics",
            "logAnalyticsConfiguration": {},
        },
    }

    monkeypatch.setattr(
        audit, "azure_query", lambda *args: data
    )

    audit.audit_environment()

    assert failures(audit) == [
        "Environment: log collection disabled"
    ]


def test_disabled_authentication(audit, monkeypatch):
    data = {
        "enabled": False,
        "provider": "Google",
        "https": True,
        "action": "RedirectToLoginPage",
    }

    monkeypatch.setattr(
        audit, "azure_query", lambda *args: data
    )

    audit.audit_authentication()

    assert failures(audit) == [
        "Authentication: enabled"
    ]


def test_anonymous_access_detected(audit, monkeypatch):
    data = {
        "enabled": True,
        "provider": "Google",
        "https": True,
        "action": "AllowAnonymous",
    }

    monkeypatch.setattr(
        audit, "azure_query", lambda *args: data
    )

    audit.audit_authentication()

    assert failures(audit) == [
        "Authentication: anonymous redirect"
    ]


def test_query_failure_is_fail_closed(
    audit, monkeypatch, capsys
):
    def broken_query(*args):
        raise TimeoutError("Synthetic timeout")

    monkeypatch.setattr(
        audit, "azure_query", broken_query
    )

    assert audit.main() == 1

    report = json.loads(capsys.readouterr().out)

    assert report["status"] == "FAIL"
    assert report["failed"] == 1
    assert report["checks"][0]["error_type"] == (
        "TimeoutError"
    )
