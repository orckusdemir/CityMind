"""Optional advisory tool investigation."""

import asyncio

from citymind.llm.provider import LLMProvider
from citymind.llm.tool_selection import select_tool
from citymind.tools.executor import (
    execute_selected_tool_safely,
)
from citymind.runtime import (
    RuntimeBudget,
    RuntimeLimitExceeded,
)


async def run_tool_investigation(
    state: dict,
    provider: LLMProvider,
    *,
    budget: RuntimeBudget | None = None,
) -> dict:
    """Select and execute at most one advisory tool."""

    try:
        if budget is not None:
            budget.ensure_active()

        selection = await asyncio.to_thread(
            select_tool,
            state,
            provider,
        )

        if budget is None:
            return await execute_selected_tool_safely(
                selection,
                state,
            )

        budget.ensure_active()

        return await execute_selected_tool_safely(
            selection,
            state,
            budget=budget,
        )

    except RuntimeLimitExceeded:
        raise

    except Exception:
        if budget is not None:
            budget.ensure_active()

        return {
            "tool_status": "unavailable",
            "tool_result": None,
        }
