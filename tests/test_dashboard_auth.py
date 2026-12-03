"""Dashboard authorization regression tests."""

import pytest

from citymind.dashboard.auth import is_authorized


VALID_HEADERS = {
    "X-MS-CLIENT-PRINCIPAL-ID": "test-user",
    "X-MS-CLIENT-PRINCIPAL-IDP": "google",
}


@pytest.fixture(autouse=True)
def configure_auth(monkeypatch):
    monkeypatch.setenv(
        "CITYMIND_DASHBOARD_AUTH_MODE", "azure"
    )
    monkeypatch.setenv(
        "CITYMIND_ALLOWED_PRINCIPAL_ID", "test-user"
    )


def test_authorized_identity():
    assert is_authorized(VALID_HEADERS)


def test_anonymous_user():
    assert not is_authorized({})


def test_unknown_identity():
    assert not is_authorized({
        **VALID_HEADERS,
        "X-MS-CLIENT-PRINCIPAL-ID": "other-user",
    })


def test_invalid_provider():
    assert not is_authorized({
        **VALID_HEADERS,
        "X-MS-CLIENT-PRINCIPAL-IDP": "other-provider",
    })


def test_missing_configuration(monkeypatch):
    monkeypatch.delenv(
        "CITYMIND_ALLOWED_PRINCIPAL_ID",
        raising=False,
    )
    assert not is_authorized(VALID_HEADERS)


def test_local_docker(monkeypatch):
    monkeypatch.setenv(
        "CITYMIND_DASHBOARD_AUTH_MODE", "local"
    )
    monkeypatch.setenv(
        "CITYMIND_DASHBOARD_API_URL", "http://api:8000"
    )
    assert is_authorized({})


def test_cloud_local_bypass(monkeypatch):
    monkeypatch.setenv(
        "CITYMIND_DASHBOARD_AUTH_MODE", "local"
    )
    monkeypatch.setenv(
        "CITYMIND_DASHBOARD_API_URL",
        "https://example.com",
    )
    assert not is_authorized({})


def test_invalid_auth_mode(monkeypatch):
    monkeypatch.setenv(
        "CITYMIND_DASHBOARD_AUTH_MODE", "invalid"
    )
    assert not is_authorized(VALID_HEADERS)
