"""Correlation between audit events and workflow runtime."""

from citymind.audit.schemas import new_identifier
from citymind.runtime.context import active_runtime


def get_active_correlation_id() -> str | None:
    """Return the current workflow correlation identifier."""

    context = active_runtime.get()

    if context is None:
        return None

    return context.correlation_id


def resolve_correlation_id() -> str:
    """Reuse the active workflow ID or create a standalone ID."""

    correlation_id = get_active_correlation_id()

    if correlation_id is not None:
        return correlation_id

    return new_identifier()


from contextvars import ContextVar

active_audit_correlation = ContextVar(
    "citymind_audit_correlation",
    default=None,
)

def resolve_operation_correlation_id() -> str:
    """Reuse workflow or parent operation correlation."""

    return (
        get_active_correlation_id()
        or active_audit_correlation.get()
        or new_identifier()
    )
