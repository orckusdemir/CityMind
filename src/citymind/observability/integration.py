"""Bridge between audit lifecycle and observability."""

from contextlib import contextmanager

from citymind.observability.tracing import trace_operation

@contextmanager
def observe_operation(component, correlation_id: str):
    """Observe an existing operation without capturing state."""

    with trace_operation(
        component=component.value,
        correlation_id=correlation_id,
    ) as observation:
        yield observation
