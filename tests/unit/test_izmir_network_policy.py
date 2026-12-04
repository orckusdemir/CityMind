import pytest

from citymind.network.client import SecureHTTPClient
from citymind.network.config import (
    RetryPolicy,
    get_provider_policy,
)
from citymind.network.errors import URLPolicyViolation
from citymind.network.url_policy import validate_outbound_url


PROVIDER = "izmir_municipality"

BASE = (
    "https://openapi.izmir.bel.tr"
    "/api/ibb/cevre/havadegerleri/"
)


@pytest.mark.parametrize("url", [
    BASE + "2026-12-03",
    BASE + "2024-02-29",
    BASE + "2026-01-01",
    BASE.replace(".tr/", ".tr:443/") + "2026-12-03",
])
def test_valid_urls(url):
    assert validate_outbound_url(PROVIDER, url) == url


@pytest.mark.parametrize("url", [
    BASE + "2026-02-29",
    BASE + "2026-02-30",
    BASE + "2026-13-01",
    BASE + "2026-00-01",
    BASE + "2026-12-32",
    BASE + "0000-01-01",
    BASE + "2026-1-1",
    BASE + "20261203",
    BASE + "2026-12-03/",
    BASE + "2026-12-03?limit=100",
    BASE + "2026-12-03?",
    BASE + "2026-12-03#fragment",
    BASE + "../2026-12-03",
    BASE + "%2e%2e/2026-12-03",
    BASE + "/2026-12-03",
    BASE + "2026-12-03/extra",
    BASE,
    BASE.replace("https://", "http://") + "2026-12-03",
    BASE.replace(".tr/", ".tr:8080/") + "2026-12-03",
    BASE.replace(".tr/", ".tr.evil.com/") + "2026-12-03",
    BASE.replace("openapi.", "evil.") + "2026-12-03",
    "https://127.0.0.1/api/ibb/cevre/havadegerleri/2026-12-03",
    "https://169.254.169.254/latest/meta-data/",
    "https://openapi.izmir.bel.tr/api/other",
    "https://openapi.izmir.bel.tr@evil.com/",
])
def test_invalid_urls(url):
    with pytest.raises(URLPolicyViolation):
        validate_outbound_url(PROVIDER, url)


def test_izmir_rate_policy():
    policy = get_provider_policy(PROVIDER)
    assert policy.requests_per_minute == 1
    assert policy.max_wait_seconds == 1.0


def test_default_zero_retries():
    with SecureHTTPClient(PROVIDER) as client:
        assert client._retry_policy.max_retries == 0


def test_explicit_zero_retries():
    with SecureHTTPClient(
        PROVIDER,
        retry_policy=RetryPolicy(max_retries=0),
    ) as client:
        assert client._retry_policy.max_retries == 0


def test_positive_retries_rejected():
    with pytest.raises(ValueError):
        SecureHTTPClient(
            PROVIDER,
            retry_policy=RetryPolicy(max_retries=1),
        )


@pytest.mark.parametrize("provider,url", [
    ("openaq", "https://api.openaq.org/v3/locations"),
    ("open_meteo", "https://api.open-meteo.com/v1/forecast"),
    ("groq", "https://api.groq.com/openai/v1/chat/completions"),
])
def test_existing_provider_urls(provider, url):
    assert validate_outbound_url(provider, url) == url


@pytest.mark.parametrize("provider", [
    "openaq",
    "open_meteo",
    "groq",
])
def test_existing_provider_cannot_use_izmir_url(provider):
    with pytest.raises(URLPolicyViolation):
        validate_outbound_url(
            provider,
            BASE + "2026-12-03",
        )


@pytest.mark.parametrize("provider,limit", [
    ("openaq", 10),
    ("open_meteo", 15),
    ("groq", 5),
])
def test_existing_rate_limits(provider, limit):
    assert (
        get_provider_policy(provider).requests_per_minute
        == limit
    )
