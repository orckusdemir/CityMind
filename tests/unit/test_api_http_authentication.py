"""Exercise API-key authentication over ASGI with the actual application."""

import json
import socket
from unittest.mock import Mock

import pytest

from api_http_test_support import OPERATOR_KEY, VIEWER_KEY, api_http_app, api_http_client


MEASUREMENTS = "/api/v1/measurements"
VIEWER_ENV = "CITYMIND_API_VIEWER_KEY"
OPERATOR_ENV = "CITYMIND_API_OPERATOR_KEY"
MEASURED_AT = "2025-01-15T11:45:00Z"
MEASUREMENT = {
    "value": 42.25,
    "measured_at": MEASURED_AT,
    "source": "OpenAQ",
    "station_id": 2946,
    "sensor_id": 2078778,
    "unit": "µg/m³",
}


@pytest.fixture(autouse=True)
def forbid_read_probe_side_effects(api_http_app, tmp_path, monkeypatch):
    from citymind.actions import executor as action_executor, repository as actions
    from citymind.agents import graph, mcp_investigation, memory_node
    from citymind.api.routers import investigations
    from citymind.llm import factory
    from citymind.memory import indexer, semantic_indexer
    from citymind.network.client import SecureHTTPClient
    from citymind.runtime.graph import RuntimeGraph

    # These are request-time fail-on-call guards. The read route has no
    # operational writer path, and the optional provider paths stay disabled.
    boundaries = (
        (graph, "build_citymind_graph"),
        (RuntimeGraph, "invoke"),
        (investigations, "save_investigation"),
        (memory_node, "save_incident"),
        (memory_node, "index_sqlite_incident"),
        (indexer, "save_incident_vector"),
        (semantic_indexer, "save_semantic_document"),
        (actions, "save_action_proposal"),
        (action_executor, "execute_approved_action"),
        (factory, "create_llm_provider"),
        (mcp_investigation, "call_citymind_mcp_tool"),
        (SecureHTTPClient, "__init__"),
        (socket.socket, "connect"),
    )
    spies = []
    for owner, name in boundaries:
        spy = Mock(side_effect=AssertionError(f"Unexpected read-probe call to {name}"))
        monkeypatch.setattr(owner, name, spy)
        spies.append(spy)

    yield

    for spy in spies:
        spy.assert_not_called()
    assert not (tmp_path / "incidents.db").exists()
    assert not (tmp_path / "investigations.db").exists()
    assert not (tmp_path / "chroma").exists()


@pytest.fixture
def measurement_read(tmp_path, monkeypatch):
    from citymind.api.routers import measurements

    raw = tmp_path / "data" / "raw"
    raw.mkdir(parents=True)
    (raw / "openaq_pm25_auth_fixture.json").write_text(json.dumps({
        "source": MEASUREMENT["source"],
        "station_id": MEASUREMENT["station_id"],
        "sensor_id": MEASUREMENT["sensor_id"],
        "unit": MEASUREMENT["unit"],
        "pollutant": "pm25",
        "data": {"results": [{
            "value": MEASUREMENT["value"],
            "period": {"datetimeTo": {"utc": MEASURED_AT}},
        }]},
    }), encoding="utf-8")
    read = Mock(wraps=measurements.list_measurements)
    monkeypatch.setattr(measurements, "list_measurements", read)
    return read


@pytest.fixture
def check_audit_and_disclosure(tmp_path, caplog):
    caplog.set_level("INFO", logger="citymind.api")

    def check(response, *credentials, denied=False):
        audit = (tmp_path / "data" / "audit" / "audit.jsonl").read_text(encoding="utf-8")
        output = f"{response.text}\n{caplog.text}\n{audit}"
        if any(key and key in output for key in (VIEWER_KEY, OPERATOR_KEY, *credentials)):
            pytest.fail("A synthetic credential was disclosed in the response or logs")

        if denied:
            (event,) = [json.loads(line) for line in audit.splitlines()]
            assert event["event_type"] == "security.violation"
            assert event["component"] == "security"
            assert event["outcome"] == "blocked"
            assert event["metadata"] == {}
        else:
            assert audit == ""

    return check


def assert_authentication_denied(response):
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid API credentials"}
    assert response.headers["WWW-Authenticate"] == "APIKey"


def assert_security_unavailable(response):
    assert response.status_code == 503
    assert response.json() == {"detail": "API security unavailable"}
    assert "WWW-Authenticate" not in response.headers


@pytest.mark.parametrize(
    "key",
    [
        pytest.param(None, id="absent"),
        pytest.param("", id="empty"),
        pytest.param("CityMindTestOnlyUnknown".ljust(32, "U"), id="nonmatching"),
        pytest.param(OPERATOR_KEY + "O", id="overlong"),
        pytest.param(VIEWER_KEY.swapcase(), id="case-changed"),
        pytest.param("CityMindTestOnly!".ljust(32, "M"), id="ascii-punctuation"),
    ],
)
def test_a01_denies_invalid_api_keys(
    key, api_http_client, measurement_read, check_audit_and_disclosure,
):
    headers = {} if key is None else {"X-API-Key": key}
    response = api_http_client.get(MEASUREMENTS, headers=headers)

    assert_authentication_denied(response)
    measurement_read.assert_not_called()
    check_audit_and_disclosure(response, key, denied=True)


@pytest.mark.parametrize("transport", ["authorization", "query"])
def test_a01_denies_key_in_unsupported_transport(
    transport, api_http_client, measurement_read, check_audit_and_disclosure,
):
    if transport == "authorization":
        response = api_http_client.get(MEASUREMENTS, headers={"Authorization": f"Bearer {VIEWER_KEY}"})
    else:
        response = api_http_client.get(MEASUREMENTS, params={"X-API-Key": VIEWER_KEY})

    assert_authentication_denied(response)
    measurement_read.assert_not_called()
    check_audit_and_disclosure(response, denied=True)


@pytest.mark.parametrize(
    "key",
    [pytest.param(VIEWER_KEY, id="a02-viewer-minimum"), pytest.param(OPERATOR_KEY, id="a03-operator-maximum")],
)
def test_a02_a03_accept_configured_key_at_length_boundary(
    key, api_http_client, measurement_read, check_audit_and_disclosure,
):
    assert VIEWER_KEY != OPERATOR_KEY
    assert (len(VIEWER_KEY), len(OPERATOR_KEY)) == (32, 256)
    response = api_http_client.get(MEASUREMENTS, headers={"X-API-Key": key})

    assert response.status_code == 200
    assert response.json() == {"count": 1, "source": "local_cache", "measurements": [MEASUREMENT]}
    assert "WWW-Authenticate" not in response.headers
    measurement_read.assert_called_once_with(limit=20)
    check_audit_and_disclosure(response)


@pytest.mark.parametrize(
    "viewer, operator, plausible_key",
    [
        pytest.param(None, OPERATOR_KEY, OPERATOR_KEY, id="viewer-missing"),
        pytest.param(VIEWER_KEY, None, VIEWER_KEY, id="operator-missing"),
        pytest.param(None, None, VIEWER_KEY, id="both-missing"),
        pytest.param(VIEWER_KEY[:-1], OPERATOR_KEY, OPERATOR_KEY, id="too-short"),
        pytest.param(VIEWER_KEY, OPERATOR_KEY + "O", VIEWER_KEY, id="too-long"),
        pytest.param("!" + VIEWER_KEY[1:], OPERATOR_KEY, OPERATOR_KEY, id="punctuation"),
        pytest.param("é" + VIEWER_KEY[1:], OPERATOR_KEY, OPERATOR_KEY, id="non-ascii-config"),
    ],
)
@pytest.mark.parametrize("send_key", [False, True], ids=["absent-credential", "plausible-credential"])
def test_a04_invalid_server_configuration_takes_precedence(
    viewer, operator, plausible_key, send_key, monkeypatch, api_http_client,
    measurement_read, check_audit_and_disclosure,
):
    for name, key in ((VIEWER_ENV, viewer), (OPERATOR_ENV, operator)):
        if key is None:
            monkeypatch.delenv(name)
        else:
            monkeypatch.setenv(name, key)
    headers = {"X-API-Key": plausible_key} if send_key else {}
    response = api_http_client.get(MEASUREMENTS, headers=headers)

    assert_security_unavailable(response)
    measurement_read.assert_not_called()
    check_audit_and_disclosure(response, viewer, operator, plausible_key)


def test_a05_duplicate_configured_keys_fail_closed_and_health_stays_public(
    monkeypatch, api_http_client, measurement_read, check_audit_and_disclosure,
):
    monkeypatch.setenv(OPERATOR_ENV, VIEWER_KEY)

    protected = api_http_client.get(MEASUREMENTS, headers={"X-API-Key": VIEWER_KEY})
    public = api_http_client.get("/health")

    assert_security_unavailable(protected)
    assert public.status_code == 200
    assert public.json() == {"status": "healthy", "service": "citymind-api"}
    assert "WWW-Authenticate" not in public.headers
    measurement_read.assert_not_called()
    check_audit_and_disclosure(protected)
    check_audit_and_disclosure(public)
