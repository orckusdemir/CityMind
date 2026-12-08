"""Isolated fixtures for requests to the real CityMind ASGI application."""

import json
import socket
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from threading import BoundedSemaphore
from unittest.mock import Mock, create_autospec

import pytest
from fastapi.testclient import TestClient


VIEWER_KEY = "CityMindTestOnlyViewer".ljust(32, "V")
OPERATOR_KEY = "CityMindTestOnlyOperator".ljust(256, "O")
INVALID_KEY = "CityMindTestOnlyUnknown".ljust(32, "U")
API = "/api/v1"
INVESTIGATIONS = f"{API}/investigations"
ANALYZE = f"{API}/anomalies/analyze"
POST_PATHS = (INVESTIGATIONS, ANALYZE)
LIST_PATHS = tuple(
    f"{API}/{name}" for name in ("measurements", "anomalies", "incidents", "investigations")
)
ABSENT_UUID = "b63f21d4-56e8-4152-b124-36991231a4ac"
NOW = datetime(2025, 1, 15, 12, tzinfo=timezone.utc)
MEASURED_AT = NOW - timedelta(minutes=15)
VALID_PM = {"value": 42.0, "measured_at": MEASURED_AT.isoformat()}
OPERATOR_HEADERS = {"X-API-Key": OPERATOR_KEY}
VALIDATION_ERROR = "Request validation failed"


def assert_error(response, status, detail):
    assert response.status_code == status, response.text
    assert response.json() == {"detail": detail}


def assert_denied(response, status):
    if status == 401:
        assert_error(response, 401, "Invalid API credentials")
        assert response.headers["WWW-Authenticate"] == "APIKey"
    else:
        assert_error(response, 403, "Operator permission required")
        assert "WWW-Authenticate" not in response.headers


def assert_safe_stop(response, history_status):
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["history_status"] == history_status
    assert ("history_id" in payload) == (history_status == "saved")
    assert payload["measurement_origin"] == "user_supplied"
    assert payload["execution_mode"] == "offline"
    assert payload["llm_enabled"] is payload["live_alert_created"] is False
    result = payload["result"]
    assert result["decision"] == result["report"]["decision"] == "insufficient_evidence"
    assert result["investigation_status"] == "insufficient"
    assert "independent_measurement" in result["investigation_gaps"]
    assert result["report"]["live_alert_created"] is False
    assert "incident_id" not in result and "memory_status" not in result
    return payload


@pytest.fixture
def api_http_app(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name, value in {
        "PYTHON_DOTENV_DISABLED": "1",
        "CITYMIND_OBSERVABILITY_ENABLED": "false",
        "ANONYMIZED_TELEMETRY": "False",
        "CITYMIND_API_VIEWER_KEY": VIEWER_KEY,
        "CITYMIND_API_OPERATOR_KEY": OPERATOR_KEY,
        "CITYMIND_API_INVESTIGATIONS_ENABLED": "false",
        "CITYMIND_DB_PATH": str(tmp_path / "incidents.db"),
        "CITYMIND_INVESTIGATION_DB_PATH": str(tmp_path / "investigations.db"),
        "CITYMIND_CHROMA_PATH": str(tmp_path / "chroma"),
    }.items():
        monkeypatch.setenv(name, value)

    from citymind.api import middleware
    from citymind.api.rate_limit import RateLimiter
    from citymind.api.routers import investigations
    from citymind.audit import logger as audit_logger
    from citymind.main import app

    # The app can already be imported by test_main during collection. API
    # credentials are read per request, and the middleware reads this alias.
    monkeypatch.setattr(middleware, "api_rate_limiter", RateLimiter())
    monkeypatch.setattr(investigations, "_execution_slot", BoundedSemaphore(1))

    previous_handler = audit_logger._HANDLER
    if previous_handler is not None:
        audit_logger._LOGGER.removeHandler(previous_handler)
    monkeypatch.setattr(audit_logger, "_HANDLER", None)
    try:
        audit_logger.configure_audit_logger(tmp_path / "data" / "audit")
        yield app
    finally:
        audit_logger.close_audit_logger()
        if previous_handler is not None:
            audit_logger._LOGGER.addHandler(previous_handler)


@pytest.fixture
def api_http_client(api_http_app):
    with TestClient(api_http_app, follow_redirects=False) as client:
        yield client


class FixedUTC(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW.astimezone(tz) if tz is not None else NOW.replace(tzinfo=None)


@pytest.fixture
def fixed_measurement_clock(api_http_app, monkeypatch):
    from citymind.api.routers import anomalies
    from citymind.ingestion import data_quality
    from citymind.investigation import normalizer

    monkeypatch.setattr(anomalies, "datetime", FixedUTC)
    monkeypatch.setattr(data_quality, "datetime", FixedUTC)
    monkeypatch.setattr(normalizer, "datetime", FixedUTC)


@pytest.fixture
def enabled_investigations(fixed_measurement_clock, monkeypatch):
    from citymind.runtime.config import RuntimeLimits

    for field in RuntimeLimits.__dataclass_fields__:
        monkeypatch.delenv(f"CITYMIND_{field.upper()}", raising=False)
    monkeypatch.setenv("CITYMIND_API_INVESTIGATIONS_ENABLED", "true")


def write_cache(tmp_path, name, document):
    directory = tmp_path / "data" / "raw"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(json.dumps(document), encoding="utf-8")


@pytest.fixture
def measurement_cache(fixed_measurement_clock, tmp_path):
    write_cache(tmp_path, "openaq_pm25_http.json", {
        "source": "OpenAQ",
        "station_id": 2946,
        "sensor_id": 2078778,
        "pollutant": "pm25",
        "unit": "µg/m³",
        "data": {"results": [{
            "value": VALID_PM["value"],
            "period": {"datetimeTo": {"utc": VALID_PM["measured_at"]}},
        }]},
    })


@pytest.fixture
def investigation_context(fixed_measurement_clock, tmp_path):
    write_cache(tmp_path, "weather_http.json", {
        "source": "Open-Meteo",
        "data_type": "modeled_weather",
        "location": "Izmir, Turkiye",
        "retrieved_at": NOW.isoformat(),
        "validated_data": {
            "time": MEASURED_AT.isoformat(),
            "temperature_2m": 14.0,
            "relative_humidity_2m": 63.0,
            "wind_speed_10m": 8.0,
        },
    })
    write_cache(tmp_path, "openaq_pm25_http_history.json", {
        "source": "OpenAQ",
        "data_type": "historical_station_measurements",
        "retrieved_at": NOW.isoformat(),
        "pollutant": "pm25",
        "unit": "µg/m³",
        "station_id": 2946,
        "sensor_id": 2078778,
        "data": {"results": [
            {
                "value": 41.0,
                "period": {"datetimeTo": {
                    "utc": (MEASURED_AT - timedelta(hours=hours)).isoformat(),
                }},
            }
            for hours in (1, 2, 3, 4)
        ]},
    })


@pytest.fixture
def domain_guard(api_http_app, tmp_path, monkeypatch):
    """Check request-time aliases, including calls whose exceptions are caught."""
    from citymind.actions import executor as action_executor, repository as actions
    from citymind.agents import graph as agent_graph
    from citymind.agents import llm_fallback, mcp_investigation, memory_node
    from citymind.agents import proposal_node, tool_investigation
    from citymind.api.routers import anomalies, investigations
    from citymind.ingestion import openaq_measurements, weather
    from citymind.llm import factory
    from citymind.mcp import client as mcp_client
    from citymind.memory import indexer, semantic_indexer, semantic_store
    from citymind.network.client import SecureHTTPClient
    from citymind.runtime.graph import RuntimeGraph
    from citymind.tools import executor as tool_executor

    @contextmanager
    def guard(*, graph=0, history=0, incident=0, analysis=0, history_writer=None):
        def storage_snapshot(filename):
            path = tmp_path / filename
            return path.read_bytes() if path.exists() else None

        def forbid(name):
            return Mock(side_effect=AssertionError(f"Unexpected domain call to {name}"))

        protected_databases = {
            filename: storage_snapshot(filename)
            for filename, writes in (("incidents.db", incident), ("investigations.db", history))
            if not writes
        }
        boundaries = (
            (agent_graph, "build_citymind_graph", graph, None),
            (RuntimeGraph, "invoke", graph, None),
            (RuntimeGraph, "ainvoke", 0, None),
            (investigations, "save_investigation", history, history_writer),
            (memory_node, "save_incident", incident, None),
            (memory_node, "index_sqlite_incident", incident, None),
            # Keep the real incident indexing path through the SQLite read.
            (indexer, "save_incident_vector", incident, lambda **kwargs: "offline-test-vector"),
            (anomalies, "detect_pm25_anomaly", analysis, None),
        )
        forbidden = (
            (semantic_indexer, "index_semantic_incident"),
            (semantic_indexer, "save_semantic_document"),
            (semantic_store, "save_semantic_document"),
            (proposal_node, "action_proposal_node"),
            (actions, "save_action_proposal"),
            (action_executor, "execute_approved_action"),
            (openaq_measurements, "fetch_pm25_measurements"),
            (weather, "fetch_izmir_weather"),
            (factory, "create_llm_provider"),
            (llm_fallback, "run_safe_llm_investigation"),
            (llm_fallback, "run_llm_investigation"),
            (tool_investigation, "run_tool_investigation"),
            (tool_executor, "call_citymind_mcp_tool"),
            (mcp_investigation, "call_citymind_mcp_tool"),
            (mcp_client, "call_citymind_mcp_tool"),
            (SecureHTTPClient, "__init__"),
            (socket.socket, "connect"),
        )
        with monkeypatch.context() as patch:
            checks = []
            calls = {}
            for owner, name, count, replacement in boundaries:
                original = getattr(owner, name)
                if count:
                    implementation = original if replacement is None else replacement
                    spy = create_autospec(original, side_effect=implementation)
                else:
                    spy = forbid(name)
                patch.setattr(owner, name, spy)
                checks.append((name, spy, count))
                calls[name] = spy

            for owner, name in forbidden:
                spy = forbid(name)
                patch.setattr(owner, name, spy)
                checks.append((name, spy, 0))

            try:
                yield calls
            finally:
                for name, spy, expected in checks:
                    assert spy.call_count == expected, f"{name}: {spy.mock_calls}"
                for filename, before in protected_databases.items():
                    assert storage_snapshot(filename) == before, filename
                assert not (tmp_path / "chroma").exists()

    return guard


@pytest.fixture
def no_domain_calls(domain_guard):
    with domain_guard():
        yield
