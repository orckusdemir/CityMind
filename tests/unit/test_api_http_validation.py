"""HTTP request validation and server ownership of operational decisions."""

import json
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from api_http_test_support import (
    ABSENT_UUID,
    ANALYZE,
    API,
    INVESTIGATIONS,
    LIST_PATHS,
    OPERATOR_HEADERS,
    POST_PATHS,
    VALID_PM,
    VALIDATION_ERROR,
    api_http_app,
    api_http_client,
    assert_error,
    domain_guard,
    enabled_investigations,
    fixed_measurement_clock,
    no_domain_calls,
)


UNTRUSTED = "private-test-input"


@pytest.mark.parametrize("path", POST_PATHS)
@pytest.mark.parametrize(
    "payload",
    [
        pytest.param({"measured_at": VALID_PM["measured_at"]}, id="missing-value"),
        pytest.param({"value": VALID_PM["value"]}, id="missing-timestamp"),
        pytest.param([VALID_PM], id="non-object"),
        pytest.param({**VALID_PM, "value": UNTRUSTED}, id="nonnumeric"),
        pytest.param({**VALID_PM, "value": "42.0"}, id="numeric-string"),
        pytest.param({**VALID_PM, "value": True}, id="boolean"),
        pytest.param({**VALID_PM, "value": -1}, id="negative"),
        pytest.param({**VALID_PM, "value": float("nan")}, id="nan"),
        pytest.param({**VALID_PM, "value": float("inf")}, id="positive-infinity"),
        pytest.param({**VALID_PM, "value": float("-inf")}, id="negative-infinity"),
        pytest.param({**VALID_PM, "value": 10**400}, id="unrepresentable-number"),
        pytest.param({**VALID_PM, "measured_at": UNTRUSTED}, id="invalid-timestamp"),
        pytest.param({**VALID_PM, "measured_at": "2025-01-15T11:45:00"}, id="naive-timestamp"),
    ],
)
@pytest.mark.usefixtures("enabled_investigations", "no_domain_calls")
def test_invalid_measurements_are_rejected(path, payload, api_http_client):
    # Encode explicitly so the client sends non-finite literals to the app.
    response = api_http_client.post(
        path, headers={**OPERATOR_HEADERS, "Content-Type": "application/json"},
        content=json.dumps(payload).encode(),
    )
    assert_error(response, 422, VALIDATION_ERROR)
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"


@pytest.mark.parametrize("path", POST_PATHS)
@pytest.mark.parametrize(
    "field,value",
    [
        ("measurement_origin", "trusted_local_cache"),
        ("decision", "requires_investigation"),
        ("operational_sufficiency", True),
        ("investigation_status", "sufficient"),
        ("incident_id", 31415),
        ("history_id", ABSENT_UUID),
        ("history_status", "saved"),
        ("investigation_gap_assessments", {"independent_measurement": "resolved"}),
        ("investigation_evidence", [{"source": "synthetic", "kind": "independent_measurement"}]),
        ("simulation_sufficiency", True),
        ("synthetic_replay", True),
        ("selected_tool", "measurement_quality"),
        ("enable_tools", True),
        ("enable_actions", True),
        ("action_proposal", {"action_type": "notify_operator"}),
        ("live_alert_created", True),
    ],
)
@pytest.mark.usefixtures("enabled_investigations", "no_domain_calls")
def test_request_cannot_supply_authority(path, field, value, api_http_client):
    response = api_http_client.post(path, headers=OPERATOR_HEADERS, json={**VALID_PM, field: value})
    assert_error(response, 422, VALIDATION_ERROR)


@pytest.mark.parametrize("path", LIST_PATHS)
@pytest.mark.parametrize("limit,status", [(0, 422), (101, 422), (UNTRUSTED, 422), (1, 200), (100, 200)])
@pytest.mark.usefixtures("no_domain_calls")
def test_list_limit_boundaries(path, limit, status, api_http_client):
    response = api_http_client.get(path, headers=OPERATOR_HEADERS, params={"limit": limit})
    if status == 422:
        assert_error(response, 422, VALIDATION_ERROR)
    else:
        assert response.status_code == 200, response.text
        assert response.json()["count"] == 0


@pytest.mark.parametrize(
    "path,status,detail",
    [
        (f"{API}/incidents/{UNTRUSTED}", 422, VALIDATION_ERROR),
        (f"{API}/incidents/0", 422, VALIDATION_ERROR),
        (f"{API}/incidents/{2**63}", 422, VALIDATION_ERROR),
        (f"{API}/incidents/{2**63 - 1}", 404, "Incident not found"),
        (f"{INVESTIGATIONS}/{UNTRUSTED}", 422, VALIDATION_ERROR),
        (f"{INVESTIGATIONS}/{ABSENT_UUID}", 404, "Investigation not found"),
    ],
)
@pytest.mark.usefixtures("no_domain_calls")
def test_record_identifiers(path, status, detail, api_http_client):
    assert_error(api_http_client.get(path, headers=OPERATOR_HEADERS), status, detail)


@pytest.mark.parametrize("path", POST_PATHS)
@pytest.mark.parametrize(
    "timestamp,utc_seconds",
    [pytest.param(0, 0, id="epoch-seconds"), pytest.param(946684800000, 946684800, id="epoch-milliseconds")],
)
def test_numeric_timestamps_are_coerced(
    path, timestamp, utc_seconds, api_http_client, enabled_investigations, domain_guard,
):
    # Use historical timestamps so any freshness claim would fail explicitly.
    expected = datetime.fromtimestamp(utc_seconds, timezone.utc).isoformat()
    investigation = path == INVESTIGATIONS
    with domain_guard(
        graph=int(investigation), incident=int(investigation), analysis=int(not investigation),
    ):
        response = api_http_client.post(
            path, headers=OPERATOR_HEADERS, json={"value": 0, "measured_at": timestamp},
        )

    assert response.status_code == 200, response.text
    result = response.json()
    if investigation:
        assert result["history_status"] == "not_applicable"
        assert result["result"]["quality_result"]["measured_at"] == expected
        assert result["result"]["decision"] == "historical_analysis_only"
    else:
        assert result["value"] == 0
        assert result["data_status"] == "stale"
        assert result["eligible_for_live_alert"] is False


def test_zero_with_valid_timezone_offset(api_http_client, fixed_measurement_clock, domain_guard):
    with domain_guard(analysis=1):
        response = api_http_client.post(
            ANALYZE, headers=OPERATOR_HEADERS,
            json={"value": 0, "measured_at": "2025-01-15T13:45:00+02:00"},
        )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["value"] == 0
    assert result["data_status"] == "fresh"
    assert result["severity"] == "normal"
    assert result["live_alert_created"] is False


def test_extreme_timezone_boundary(api_http_app, enabled_investigations, domain_guard):
    payload = {"value": VALID_PM["value"], "measured_at": "0001-01-01T00:00:00+14:00"}
    with TestClient(api_http_app, raise_server_exceptions=False) as client:
        with domain_guard(graph=1):
            investigation = client.post(INVESTIGATIONS, headers=OPERATOR_HEADERS, json=payload)
        assert investigation.status_code == 200, investigation.text
        result = investigation.json()
        assert result["result"] == {"coordination_status": "rejected"}
        assert result["history_status"] == "not_applicable"
        assert "history_id" not in result

        with domain_guard(analysis=0):
            anomaly = client.post(ANALYZE, headers=OPERATOR_HEADERS, json=payload)

    if anomaly.status_code == 500:
        assert_error(anomaly, 500, "Internal server error")
    # Keep a server error visible as a regression for the anomaly endpoint.
    assert_error(anomaly, 422, VALIDATION_ERROR)
