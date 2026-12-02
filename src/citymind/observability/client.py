"""Optional Langfuse client lifecycle management."""

import logging
import os
from threading import RLock
from typing import TYPE_CHECKING

from citymind.observability.config import (
    load_observability_config,
)

if TYPE_CHECKING:
    from langfuse import Langfuse


_LOGGER = logging.getLogger(
    "citymind.observability.health"
)

_LOCK = RLock()
_CLIENT: "Langfuse | None" = None
_INITIALIZATION_ATTEMPTED = False
_CLOSED = False


def _mask_payload(data):
    """Prevent application payloads from being exported."""
    return "[REDACTED]"


def _should_export_span(span) -> bool:
    """Restrict exported spans to known CITYMIND operations."""

    return span.name in {
        "citymind.workflow",
        "citymind.agent",
        "citymind.tool",
        "citymind.llm",
        "citymind.network",
    }

def get_observability_client() -> "Langfuse | None":
    """Initialize the optional client once per process."""

    global _CLIENT
    global _INITIALIZATION_ATTEMPTED

    with _LOCK:
        if _CLOSED:
            return None

        try:
            config = load_observability_config()
        except (ValueError, TypeError):
            _LOGGER.warning(
                "CITYMIND observability configuration invalid"
            )
            return None

        if not config.enabled:
            return None

        if _INITIALIZATION_ATTEMPTED:
            return _CLIENT

        _INITIALIZATION_ATTEMPTED = True

        public_key = os.getenv(
            "LANGFUSE_PUBLIC_KEY", ""
        ).strip()

        secret_key = os.getenv(
            "LANGFUSE_SECRET_KEY", ""
        ).strip()

        if not public_key or not secret_key:
            _LOGGER.warning(
                "CITYMIND observability credentials missing"
            )
            return None

        try:
            from langfuse import Langfuse
            from opentelemetry.sdk.trace import TracerProvider

            _CLIENT = Langfuse(
                public_key=public_key,
                secret_key=secret_key,
                base_url=config.host,
                environment=config.environment,
                sample_rate=config.sample_rate,
                tracing_enabled=True,
                tracer_provider=TracerProvider(),
                timeout=5,
                flush_at=20,
                flush_interval=10.0,
                debug=False,
                mask=_mask_payload,
                should_export_span=_should_export_span,
            )

            return _CLIENT

        except Exception:
            _LOGGER.warning(
                "CITYMIND observability initialization failed"
            )
            return None


def flush_observability() -> bool:
    """Flush pending telemetry when a client exists."""

    with _LOCK:
        if _CLIENT is None:
            return True

        try:
            _CLIENT.flush()
            return True

        except Exception:
            _LOGGER.warning(
                "CITYMIND observability flush failed"
            )
            return False


def shutdown_observability() -> None:
    """Release telemetry resources during shutdown."""

    global _CLIENT
    global _CLOSED

    with _LOCK:
        _CLOSED = True

        if _CLIENT is None:
            return

        try:
            _CLIENT.shutdown()

        except Exception:
            _LOGGER.warning(
                "CITYMIND observability shutdown failed"
            )

        finally:
            _CLIENT = None
