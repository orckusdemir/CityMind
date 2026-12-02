"""Isolated usage metadata for individual LLM operations."""

from contextlib import contextmanager
from contextvars import ContextVar

from citymind.llm.usage import TokenUsage
from citymind.llm.pricing import estimate_cost_usd


_active_usage = ContextVar(
    "citymind_llm_usage",
    default=None,
)


@contextmanager
def capture_generation_usage():
    """Isolate usage metadata within one operation."""

    metadata = {}
    token = _active_usage.set(metadata)

    try:
        yield metadata
    finally:
        _active_usage.reset(token)


def record_generation_usage(
    provider: str,
    model: str,
    usage: TokenUsage | None,
) -> None:
    """Record approved numeric usage without text payloads."""

    metadata = _active_usage.get()

    if metadata is None:
        return

    if provider != "groq":
        return

    metadata["provider"] = provider

    if model == "openai/gpt-oss-120b":
        metadata["model"] = model

    if type(usage) is not TokenUsage:
        return

    metadata.update(usage.to_metadata())

    cost = estimate_cost_usd(
        provider,
        model,
        usage,
    )

    if cost is not None:
        metadata["estimated_cost_usd"] = float(cost)
