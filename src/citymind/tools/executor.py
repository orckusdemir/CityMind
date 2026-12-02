"""Bounded execution of advisory CITYMIND tools."""

from citymind.runtime.context import get_active_budget

import asyncio

from citymind.audit.lifecycle import audit_scope
from citymind.audit.schemas import AuditComponent

from citymind.llm.schemas import ToolSelectionOutput
from citymind.mcp.client import call_citymind_mcp_tool
from citymind.tools.validation import bind_tool_arguments
from citymind.tools.result_validation import (
    validate_pm25_result,
    validate_measurement_quality_result,
)
from citymind.runtime import (
    RuntimeBudget,
    RuntimeLimitExceeded,
)


TOOL_TIMEOUT_SECONDS = 30


async def _execute_selected_tool(
    selection: ToolSelectionOutput,
    state: dict,
    *,
    budget: RuntimeBudget | None = None,
) -> dict | None:
    """Execute one permitted read-only tool."""

    if budget is None:
        budget = get_active_budget()

    if budget is not None:
        budget.ensure_active()

    if type(selection) is not ToolSelectionOutput:
        raise ValueError("Invalid tool selection")

    name = selection.tool_name

    if name == "no_tool":
        return None

    validators = {
        "analyze_pm25": validate_pm25_result,
        "check_measurement_quality":
            validate_measurement_quality_result,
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

    timeout = TOOL_TIMEOUT_SECONDS

    if budget is not None:
        budget.consume_tool_call()
        timeout = budget.tool_timeout()

    try:
        result = await asyncio.wait_for(
            call_citymind_mcp_tool(name, arguments),
            timeout=timeout,
        )

    except TimeoutError:
        if budget is not None:
            budget.ensure_active()
        raise

    if budget is not None:
        budget.ensure_active()

    validated_result = validators[name](
        result,
        measurement,
    )

    if budget is not None:
        budget.ensure_active()

    return validated_result


async def execute_selected_tool(
    selection: ToolSelectionOutput,
    state: dict,
    *,
    budget: RuntimeBudget | None = None,
) -> dict | None:
    """Execute a tool with safe observability metadata."""

    metadata = {}

    if type(selection) is ToolSelectionOutput:
        name = selection.tool_name

        if type(name) is str:
            if name in (
                "analyze_pm25",
                "check_measurement_quality",
            ):
                metadata["tool_name"] = name

            elif name == "no_tool":
                metadata["status"] = "not_required"

    with audit_scope(
        AuditComponent.TOOL,
        metadata=metadata,
    ):
        return await _execute_selected_tool(
            selection,
            state,
            budget=budget,
        )

async def execute_selected_tool_safely(
    selection: ToolSelectionOutput,
    state: dict,
    *,
    budget: RuntimeBudget | None = None,
) -> dict:
    """Return an advisory result or propagate runtime termination."""

    if budget is None:
        budget = get_active_budget()

    try:
        if budget is None:
            result = await execute_selected_tool(
                selection,
                state,
            )
        else:
            result = await execute_selected_tool(
                selection,
                state,
                budget=budget,
            )

        return {
            "tool_status":
                "skipped" if result is None else "completed",
            "tool_result": result,
        }

    except RuntimeLimitExceeded:
        raise

    except Exception:
        if budget is not None:
            budget.ensure_active()

        return {
            "tool_status": "unavailable",
            "tool_result": None,
        }
