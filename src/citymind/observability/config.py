"""Validated configuration for optional observability."""

import os
from dataclasses import dataclass


ALLOWED_LANGFUSE_HOSTS = frozenset({
    "https://cloud.langfuse.com",
    "https://us.cloud.langfuse.com",
})


@dataclass(frozen=True, slots=True)
class ObservabilityConfig:
    enabled: bool = False
    host: str = "https://cloud.langfuse.com"
    environment: str = "development"
    sample_rate: float = 1.0

    def __post_init__(self) -> None:
        if type(self.enabled) is not bool:
            raise ValueError("Invalid observability flag")

        if self.host not in ALLOWED_LANGFUSE_HOSTS:
            raise ValueError("Unsupported observability host")

        if self.environment not in (
            "development",
            "staging",
            "production",
        ):
            raise ValueError("Invalid observability environment")

        if (
            type(self.sample_rate) not in (int, float)
            or not 0.0 <= self.sample_rate <= 1.0
        ):
            raise ValueError("Invalid observability sample rate")


def load_observability_config() -> ObservabilityConfig:
    enabled = os.getenv(
        "CITYMIND_OBSERVABILITY_ENABLED",
        "false",
    ).strip().lower()

    if enabled not in ("true", "false"):
        raise ValueError("Invalid observability configuration")

    return ObservabilityConfig(
        enabled=enabled == "true",
        host=os.getenv(
            "CITYMIND_LANGFUSE_HOST",
            "https://cloud.langfuse.com",
        ),
        environment=os.getenv(
            "CITYMIND_OBSERVABILITY_ENVIRONMENT",
            "development",
        ),
        sample_rate=float(
            os.getenv(
                "CITYMIND_OBSERVABILITY_SAMPLE_RATE",
                "1.0",
            )
        ),
    )
