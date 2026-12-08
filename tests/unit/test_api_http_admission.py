"""Transport admission, throttling, and operational runtime budgets."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from api_http_test_support import (
    ANALYZE,
    INVESTIGATIONS,
    OPERATOR_HEADERS,
    POST_PATHS,
    VALID_PM,
    VALIDATION_ERROR,
    VIEWER_KEY,
    api_http_app,
    api_http_client,
    assert_denied,
    assert_error,
    assert_safe_stop,
    domain_guard,
    enabled_investigations,
    fixed_measurement_clock,
    investigation_context,
    no_domain_calls,
)


@pytest.fixture
def rate_clock(api_http_app, monkeypatch):
    from citymind.api import rate_limit

    clock = Mock(return_value=100.0)
    monkeypatch.setattr(rate_limit, "monotonic", clock)
    return clock


def assert_rate_limit(response, detail):
    assert_error(response, 429, detail)
    assert response.headers["Retry-After"] == "60"


@pytest.mark.parametrize("configured", [None, "false"], ids=["default", "explicitly-disabled"])
@pytest.mark.usefixtures("no_domain_calls")
def test_investigations_disabled_by_default(configured, api_http_client, monkeypatch):
    if configured is None:
        monkeypatch.delenv("CITYMIND_API_INVESTIGATIONS_ENABLED")
    response = api_http_client.post(INVESTIGATIONS, headers=OPERATOR_HEADERS, json=VALID_PM)
    assert_error(response, 503, "Investigation execution is disabled")
    history = api_http_client.get(INVESTIGATIONS, headers=OPERATOR_HEADERS)
    assert history.status_code == 200
    assert history.json() == {"count": 0, "investigations": []}


@pytest.mark.usefixtures("no_domain_calls")
def test_general_limit_expiry_and_probe_exemptions(api_http_client, rate_clock):
    for _ in range(120):
        assert api_http_client.get("/").status_code == 200

    rate_clock.return_value = 159.999
    for headers in ({}, OPERATOR_HEADERS):
        assert_rate_limit(
            api_http_client.get(INVESTIGATIONS, headers=headers), "API rate limit exceeded",
        )
    for path in ("/health", "/ready"):
        assert api_http_client.get(path).status_code == 200

    rate_clock.return_value = 160.0
    assert_denied(api_http_client.get(INVESTIGATIONS), 401)
    assert api_http_client.get(INVESTIGATIONS, headers=OPERATOR_HEADERS).status_code == 200


def test_operation_buckets_are_independent_and_expire(api_http_client, rate_clock, domain_guard):
    viewer = {"X-API-Key": VIEWER_KEY}
    with domain_guard():
        for _ in range(5):
            assert_denied(api_http_client.post(INVESTIGATIONS, headers=viewer, json=VALID_PM), 403)

        rate_clock.return_value = 101.0
        for _ in range(20):
            assert_denied(api_http_client.post(ANALYZE, headers=viewer, json=VALID_PM), 403)
        for path in (INVESTIGATIONS + "/", ANALYZE + "/"):
            assert_rate_limit(
                api_http_client.post(path, headers=OPERATOR_HEADERS, json=VALID_PM),
                "Operation rate limit exceeded",
            )

        rate_clock.return_value = 160.0
        assert_error(
            api_http_client.post(INVESTIGATIONS, headers=OPERATOR_HEADERS, json=VALID_PM),
            503, "Investigation execution is disabled",
        )
        assert_rate_limit(
            api_http_client.post(ANALYZE, headers=OPERATOR_HEADERS, json=VALID_PM),
            "Operation rate limit exceeded",
        )

    rate_clock.return_value = 161.0
    with domain_guard(analysis=1):
        analysis = api_http_client.post(ANALYZE, headers=OPERATOR_HEADERS, json=VALID_PM)
    assert analysis.status_code == 200


@pytest.mark.parametrize("path", POST_PATHS)
@pytest.mark.parametrize(
    "headers,body,status,detail",
    [
        pytest.param([], b"{", 422, VALIDATION_ERROR, id="malformed-json"),
        pytest.param(
            [("Content-Length", str(16 * 1024 + 1))], b"{}", 413, "Request body too large",
            id="oversized-declaration",
        ),
        pytest.param(
            [("Content-Length", "2")], b" " * (16 * 1024 + 1), 413, "Request body too large",
            id="oversized-actual",
        ),
        pytest.param(
            [("Content-Length", "invalid")], b"{}", 400, "Invalid content length",
            id="invalid-length",
        ),
        pytest.param(
            [("Content-Length", "-2")], b"{}", 400, "Invalid content length",
            id="negative-length",
        ),
        pytest.param(
            [("Content-Length", "2"), ("Content-Length", "2")], b"{}", 400, "Invalid content length",
            id="duplicate-length",
        ),
    ],
)
@pytest.mark.usefixtures("enabled_investigations", "no_domain_calls")
def test_transport_rejection_precedes_authentication(path, headers, body, status, detail, api_http_client):
    # Preserve the individual header values that the TestClient passes to ASGI.
    response = api_http_client.post(
        path, headers=[("Content-Type", "application/json"), *headers], content=body,
    )
    assert_error(response, status, detail)


@pytest.mark.parametrize("path", POST_PATHS)
@pytest.mark.parametrize("key,status", [(None, 401), (VIEWER_KEY, 403)])
@pytest.mark.usefixtures("enabled_investigations", "no_domain_calls")
def test_authentication_and_role_precede_schema_validation(path, key, status, api_http_client):
    headers = {} if key is None else {"X-API-Key": key}
    assert_denied(api_http_client.post(path, headers=headers, json={}), status)


@pytest.mark.usefixtures("enabled_investigations", "investigation_context")
def test_busy_slot_releases_for_next_request(api_http_client, domain_guard):
    from citymind.api.routers.investigations import _execution_slot

    assert _execution_slot.acquire(blocking=False)
    try:
        with domain_guard():
            assert_denied(api_http_client.post(INVESTIGATIONS, json=VALID_PM), 401)
            busy = api_http_client.post(INVESTIGATIONS, headers=OPERATOR_HEADERS, json=VALID_PM)
        assert_error(busy, 429, "Investigation already running")
        assert "Retry-After" not in busy.headers
    finally:
        _execution_slot.release()

    with domain_guard(graph=1, history=1):
        admitted = api_http_client.post(INVESTIGATIONS, headers=OPERATOR_HEADERS, json=VALID_PM)
    assert_safe_stop(admitted, "saved")


@pytest.mark.parametrize(
    "limit,error_class",
    [
        ("steps", "AgentStepLimitExceeded"),
        ("tools", "ToolCallLimitExceeded"),
        ("deadline", "RuntimeDeadlineExceeded"),
    ],
)
@pytest.mark.usefixtures("enabled_investigations", "investigation_context")
def test_hard_limits_reject_without_history(limit, error_class, api_http_client, domain_guard, monkeypatch, tmp_path):
    from citymind.investigation import collector
    from citymind.runtime import budget, errors

    with monkeypatch.context() as limits:
        clock = Mock(return_value=100.0)
        limits.setattr(budget, "time", SimpleNamespace(monotonic=clock))
        if limit == "deadline":
            read = collector.read_source_records

            def read_at_deadline(source, **kwargs):
                if source == "pm25_history":
                    clock.return_value = 160.0
                return read(source, **kwargs)

            limits.setattr(collector, "read_source_records", read_at_deadline)
        else:
            limits.setenv("CITYMIND_MAX_AGENT_STEPS", "6" if limit == "steps" else "7")
            limits.setenv("CITYMIND_MAX_TOOL_CALLS", "2" if limit == "steps" else "1")

        with domain_guard(graph=1):
            response = api_http_client.post(INVESTIGATIONS, headers=OPERATOR_HEADERS, json=VALID_PM)
        assert_error(response, 503, "Investigation runtime limit reached")

    audit = tmp_path / "data" / "audit" / "audit.jsonl"
    events = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()]
    (event,) = [item for item in events if item["event_type"] == "runtime.limit_exceeded"]
    assert event["metadata"]["error_code"] == getattr(errors, error_class).code
    assert not (tmp_path / "investigations.db").exists()

    with domain_guard(graph=1, history=1):
        response = api_http_client.post(INVESTIGATIONS, headers=OPERATOR_HEADERS, json=VALID_PM)
    assert_safe_stop(response, "saved")
