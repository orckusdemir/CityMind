"""Bounded execution of advisory CITYMIND tools."""

import asyncio

from citymind.llm.schemas import ToolSelectionOutput
from citymind.mcp.client import call_citymind_mcp_tool
from citymind.tools.validation import bind_tool_arguments
from citymind.tools.result_validation import (
    validate_pm25_result,
    validate_measurement_quality_result,
)


TOOL_TIMEOUT_SECONDS = 30


async def execute_selected_tool(
    selection: ToolSelectionOutput,
    state: dict,
) -> dict | None:
    """Execute at most one permitted read-only tool."""

    if type(selection) is not ToolSelectionOutput:
        raise ValueError("Invalid tool selection")

    name = selection.tool_name

    if name == "no_tool":
        return None

    validators = {
        "analyze_pm25": validate_pm25_result,
        "check_measurement_quality": validate_measurement_quality_result,
    }

    if name not in validators:
        raise ValueError("Unsupported tool execution")

    arguments = bind_tool_arguments(name, state)

    measurement = {
        "value": arguments["value"],
        "period": {
            "datetimeTo": {
                "utc": arguments["measured_at"],
            },
        },
    }

    result = await asyncio.wait_for(
        call_citymind_mcp_tool(name, arguments),
        timeout=TOOL_TIMEOUT_SECONDS,
    )

    return validators[name](result, measurement)


async def execute_selected_tool_safely(
    selection: ToolSelectionOutput,
    state: dict,
) -> dict:
    """Return an advisory result or fail safely."""

    try:
        result = await execute_selected_tool(selection, state)

        return {
            "tool_status": "skipped" if result is None else "completed",
            "tool_result": result,
        }

    except Exception:
        return {
            "tool_status": "unavailable",
            "tool_result": None,
        }
