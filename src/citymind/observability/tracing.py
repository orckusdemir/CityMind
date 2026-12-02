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
    *,
    metadata: dict | None = None,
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
    error_code = None
    outcome = "success"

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

    except BaseException as exc:
        from citymind.runtime.errors import RuntimeLimitExceeded

        failed = True
        outcome = "failure"

        if isinstance(exc, RuntimeLimitExceeded):
            error_code = exc.code

            if component == "tool":
                outcome = "blocked"

        elif isinstance(exc, TimeoutError):
            error_code = "timeout"

        else:
            error_code = "operation_failed"

        raise

    finally:
        try:
            duration_ms = max(
                0,
                int((monotonic() - started_at) * 1000),
            )

            from citymind.audit.metadata import (
                sanitize_audit_metadata,
            )

            details = dict(metadata or {})
            details["duration_ms"] = duration_ms

            if error_code is not None:
                details["error_code"] = error_code

            safe_metadata = sanitize_audit_metadata(
                details
            )

            if (
                not failed
                and component == "tool"
                and safe_metadata.get("status") == "not_required"
            ):
                outcome = "skipped"

            safe_metadata["component"] = component
            safe_metadata["outcome"] = outcome

            observation.update(
                level=(
                    "WARNING" if outcome == "blocked"
                    else "ERROR" if failed
                    else "DEFAULT"
                ),
                metadata=safe_metadata,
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
