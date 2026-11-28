"""Optional advisory tool investigation."""

import asyncio

from citymind.llm.provider import LLMProvider
from citymind.llm.tool_selection import select_tool
from citymind.tools.executor import execute_selected_tool_safely


async def run_tool_investigation(
    state: dict,
    provider: LLMProvider,
) -> dict:
    """Select and execute at most one advisory tool."""

    try:
        selection = await asyncio.to_thread(
            select_tool, state, provider
        )

        return await execute_selected_tool_safely(
            selection, state
        )

    except Exception:
        return {
            "tool_status": "unavailable",
            "tool_result": None,
        }
