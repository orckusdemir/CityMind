"""Integration between audit and observability."""

from contextlib import contextmanager

from citymind.observability.tracing import trace_operation

@contextmanager
def observe_operation(
    component,
    correlation_id: str,
    *,
    metadata: dict | None = None,
):
    """Observe an operation using approved metadata."""

    with trace_operation(
        component=component.value,
        correlation_id=correlation_id,
        metadata=metadata,
    ) as observation:
        yield observation
