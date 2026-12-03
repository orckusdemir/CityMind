"""CITYMIND dashboard access control."""

import os
import hmac
from collections.abc import Mapping


def is_authorized(
    headers: Mapping[str, str],
) -> bool:
    """Fail closed unless the configured identity matches."""

    mode = os.getenv(
        "CITYMIND_DASHBOARD_AUTH_MODE",
        "local",
    )

    api_url = os.getenv(
        "CITYMIND_DASHBOARD_API_URL",
        "http://127.0.0.1:8000",
    ).rstrip("/")

    if mode == "local":
        return api_url in {
            "http://localhost:8000",
            "http://127.0.0.1:8000",
            "http://api:8000",
        }

    if mode != "azure":
        return False

    expected = os.getenv(
        "CITYMIND_ALLOWED_PRINCIPAL_ID",
        "",
    )

    normalized = {
        key.lower(): value
        for key, value in headers.items()
    }

    provider = normalized.get(
        "x-ms-client-principal-idp",
        "",
    )

    principal = normalized.get(
        "x-ms-client-principal-id",
        "",
    )

    if provider.lower() != "google":
        return False

    if not expected or not principal:
        return False

    if not expected.isascii() or not principal.isascii():
        return False

    return hmac.compare_digest(
        expected,
        principal,
    )
