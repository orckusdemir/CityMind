"""Optional advisory tool investigation."""

import asyncio

from citymind.llm.errors import ToolSelectionRejected
from citymind.llm.provider import LLMProvider
from citymind.llm.tool_selection import select_tool
from citymind.runtime import RuntimeBudget, RuntimeLimitExceeded
from citymind.runtime.context import get_active_budget
from citymind.tools.executor import ToolDispatch, ToolTransport, dispatch_advisory_tool


async def run_advisory_tool(
    state: dict,
    provider: LLMProvider,
    *,
    budget: RuntimeBudget | None = None,
    city_id: str | None = None,
    transport: ToolTransport | None = None,
) -> ToolDispatch:
    """Select and dispatch at most one read-only advisory tool."""
    budget = budget if budget is not None else get_active_budget()
    try:
        if budget is not None:
            budget.ensure_active()
        selection = await asyncio.to_thread(select_tool, state, provider, city_id=city_id)
    except RuntimeLimitExceeded:
        raise
    except ToolSelectionRejected:
        reason = "not_permitted"
    except Exception:
        reason = "selection_failed"
    else:
        return await dispatch_advisory_tool(
            selection, state, budget=budget, city_id=city_id, transport=transport,
        )

    if budget is not None:
        budget.ensure_active()
    return {
        "tool_status": "unavailable",
        "tool_name": None,
        "tool_result": None,
        "tool_reason": reason,
    }


async def run_tool_investigation(
    state: dict,
    provider: LLMProvider,
    *,
    budget: RuntimeBudget | None = None,
) -> dict:
    """Project the original advisory graph's result fields."""
    outcome = await run_advisory_tool(state, provider, budget=budget)
    return {key: outcome[key] for key in ("tool_status", "tool_result")}
