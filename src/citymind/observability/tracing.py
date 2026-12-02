"""Payload-free observability for CITYMIND operations."""

import logging
from contextlib import contextmanager
from time import monotonic
from uuid import UUID

from citymind.observability.client import (
    get_observability_client,
)


from citymind.observability.context import (
    bind_observation,
    get_active_trace_context,
)


_LOGGER = logging.getLogger(
    "citymind.observability.health"
)

_OPERATION_TYPES = {
    "workflow": "chain",
    "agent": "agent",
    "tool": "tool",
    "llm": "generation",
    "network": "span",
}


@contextmanager
def trace_operation(
    component: str,
    correlation_id: str,
):
    """Trace an operation without capturing its payload."""

    if component not in _OPERATION_TYPES:
        yield None
        return

    try:
        canonical_id = str(UUID(correlation_id))
        client = get_observability_client()

        if client is None:
            observation = None
        else:
            trace_id = client.create_trace_id(
                seed=canonical_id,
            )

            parent = get_active_trace_context(
                canonical_id,
            )

            trace_context = {
                "trace_id": trace_id,
            }

            if parent is not None:
                trace_context["trace_id"] = parent.trace_id
                trace_context["parent_span_id"] = (
                    parent.span_id
                )

            observation = client.start_observation(
                name=f"citymind.{component}",
                as_type=_OPERATION_TYPES[component],
                trace_context=trace_context,
            )

    except Exception:
        _LOGGER.warning(
            "CITYMIND observation initialization failed"
        )
        observation = None

    if observation is None:
        yield None
        return

    started_at = monotonic()
    failed = False

    try:
        if component == "workflow":
            # Workflow streaming context will be bound
            # at individual execution boundaries.
            yield observation
        else:
            with bind_observation(
                observation,
                canonical_id,
            ):
                yield observation

    except BaseException:
        failed = True
        raise

    finally:
        try:
            duration_ms = max(
                0,
                int((monotonic() - started_at) * 1000),
            )

            observation.update(
                level="ERROR" if failed else "DEFAULT",
                metadata={
                    "component": component,
                    "duration_ms": duration_ms,
                    "outcome": (
                        "failure" if failed else "success"
                    ),
                },
            )

        except Exception:
            _LOGGER.warning(
                "CITYMIND observation update failed"
            )

        finally:
            try:
                observation.end()

            except Exception:
                _LOGGER.warning(
                    "CITYMIND observation shutdown failed"
                )
