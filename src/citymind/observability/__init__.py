"""CITYMIND optional observability infrastructure."""

from citymind.observability.client import (
    get_observability_client,
    flush_observability,
    shutdown_observability,
)

from citymind.observability.config import (
    ObservabilityConfig,
    load_observability_config,
)

__all__ = [
    "ObservabilityConfig",
    "load_observability_config",
    "get_observability_client",
    "flush_observability",
    "shutdown_observability",
]

from citymind.observability.tracing import (
    trace_operation,
)

__all__.append("trace_operation")
