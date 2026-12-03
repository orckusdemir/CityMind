"""CITYMIND dashboard configuration."""

import os

from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True, slots=True)
class DashboardConfig:

    api_url: str
    api_key: str = field(repr=False)
    timeout_seconds: float = 10.0


def load_dashboard_config() -> DashboardConfig:

    load_dotenv(
        dotenv_path=Path(".env"),
        override=False,
    )

    api_url = os.getenv(
        "CITYMIND_DASHBOARD_API_URL",
        "http://127.0.0.1:8000",
    ).rstrip("/")

    allowed_urls = {
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://api:8000",
        "https://ca-citymind-api-v2.internal.agreeablebay-fdb011aa.francecentral.azurecontainerapps.io",
    }

    if api_url not in allowed_urls:
        raise ValueError(
            "Dashboard API address is not permitted"
        )

    api_key = os.getenv(
        "CITYMIND_API_VIEWER_KEY",
        "",
    )

    if (
        not 32 <= len(api_key) <= 256
        or not api_key.isascii()
        or not api_key.isalnum()
    ):
        raise ValueError(
            "Dashboard credentials are unavailable"
        )

    return DashboardConfig(
        api_url=api_url,
        api_key=api_key,
    )
