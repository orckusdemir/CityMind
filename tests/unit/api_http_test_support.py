"""Isolated fixtures for requests to the real CityMind ASGI application."""

from threading import BoundedSemaphore

import pytest
from fastapi.testclient import TestClient


VIEWER_KEY = "CityMindTestOnlyViewer".ljust(32, "V")
OPERATOR_KEY = "CityMindTestOnlyOperator".ljust(256, "O")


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
