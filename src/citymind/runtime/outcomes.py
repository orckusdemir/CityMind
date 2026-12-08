"""Runtime accounting for graph node outcomes."""

from citymind.runtime.budget import RuntimeBudget


FAILURE_STATUSES = frozenset({
    "unavailable",
    "failed",
    "error",
})

STATUS_FIELDS = (
    "llm_status",
    "tool_status",
    "rag_status",
    "monitoring_status",
    "memory_status",
    "vector_status",
    "proposal_status",
    "investigation_status",
)


def record_node_outcome(
    budget: RuntimeBudget,
    result: dict,
) -> None:
    """Record one outcome per completed graph node."""

    budget.ensure_active()

    failed = any(
        isinstance(result.get(field), str)
        and result[field] in FAILURE_STATUSES
        for field in STATUS_FIELDS
    )

    if failed:
        budget.record_failure()
    else:
        budget.record_success()
