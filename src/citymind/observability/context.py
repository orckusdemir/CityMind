"""Execution-local observability context management."""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TraceContext:
    """Immutable parent observation reference."""

    correlation_id: str
    trace_id: str
    span_id: str


_active_trace_context: ContextVar[
    TraceContext | None
] = ContextVar(
    "citymind_active_trace_context",
    default=None,
)


def get_active_trace_context(
    correlation_id: str,
) -> TraceContext | None:
    """Return context only for the matching operation."""

    context = _active_trace_context.get()

    if context is None:
        return None

    if context.correlation_id != correlation_id:
        return None

    return context


@contextmanager
def bind_trace_context(context: TraceContext):
    """Bind context for a bounded execution scope."""

    token = _active_trace_context.set(context)

    try:
        yield context

    finally:
        _active_trace_context.reset(token)


def context_from_observation(
    observation,
    correlation_id: str,
) -> TraceContext | None:
    """Extract a safe observation reference."""

    if observation is None:
        return None

    try:
        trace_id = observation.trace_id
        span_id = observation.id

        if not isinstance(trace_id, str):
            return None

        if not isinstance(span_id, str):
            return None

        if len(trace_id) != 32 or len(span_id) != 16:
            return None

        if int(trace_id, 16) == 0:
            return None

        if int(span_id, 16) == 0:
            return None

        return TraceContext(
            correlation_id=correlation_id,
            trace_id=trace_id,
            span_id=span_id,
        )

    except Exception:
        return None


@contextmanager
def bind_observation(
    observation,
    correlation_id: str,
):
    """Bind an observation only during active execution."""

    context = context_from_observation(
        observation,
        correlation_id,
    )

    token = _active_trace_context.set(context)

    try:
        yield context

    finally:
        _active_trace_context.reset(token)
