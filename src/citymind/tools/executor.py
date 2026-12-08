"""Bounded execution of advisory CITYMIND tools."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Literal, TypedDict

from citymind.audit.lifecycle import audit_scope
from citymind.audit.schemas import AuditComponent
from citymind.llm.schemas import ToolSelectionOutput
from citymind.mcp.client import call_citymind_mcp_tool
from citymind.mcp.errors import (
    MCPConnectionError,
    MCPInvalidResponseError,
)
from citymind.runtime import RuntimeBudget, RuntimeLimitExceeded
from citymind.runtime.context import get_active_budget
from citymind.tools.registry import advisory_tools, get_tool_spec
from citymind.tools.validation import bind_tool_arguments


TOOL_TIMEOUT_SECONDS = 30
ToolTransport = Callable[[str, dict], Awaitable[dict]]
ToolStatus = Literal["skipped", "completed", "unavailable"]
ToolReason = Literal[
    "not_selected", "validated", "not_permitted", "invalid_arguments",
    "timeout", "invalid_result", "connection_error", "execution_error",
    "selection_failed",
]


class ToolDispatch(TypedDict):
    tool_status: ToolStatus
    tool_name: str | None
    tool_result: dict | None
    tool_reason: ToolReason


class _ToolRejected(ValueError):
    def __init__(self, reason: Literal["not_permitted", "invalid_arguments"]):
        super().__init__(reason)
        self.reason = reason


async def execute_selected_tool(
    selection: ToolSelectionOutput,
    state: dict,
    *,
    budget: RuntimeBudget | None = None,
    city_id: str | None = None,
    transport: ToolTransport | None = None,
) -> dict | None:
    """Bind trusted arguments, dispatch once, and validate the response."""
    budget = budget if budget is not None else get_active_budget()
    if budget is not None:
        budget.ensure_active()

    name = getattr(selection, "tool_name", None) if type(selection) is ToolSelectionOutput else None
    skipped = type(name) is str and name == "no_tool"
    permitted = type(name) is str and name in advisory_tools(city_id=city_id)
    metadata = {"tool_name": name} if permitted else {}
    if skipped:
        metadata = {"status": "not_required"}

    with audit_scope(AuditComponent.TOOL, metadata=metadata):
        if skipped:
            return None
        if not permitted:
            raise _ToolRejected("not_permitted")

        try:
            arguments = bind_tool_arguments(name, state, city_id=city_id)
        except (ValueError, TypeError):
            raise _ToolRejected("invalid_arguments") from None

        timeout = TOOL_TIMEOUT_SECONDS
        if budget is not None:
            budget.consume_tool_call()
            timeout = budget.tool_timeout()

        call = call_citymind_mcp_tool if transport is None else transport
        try:
            result = await asyncio.wait_for(call(name, dict(arguments)), timeout=timeout)
        except TimeoutError:
            if budget is not None:
                budget.ensure_active()
            raise

        if budget is not None:
            budget.ensure_active()

        validated = get_tool_spec(name).validate_result(result, arguments)
        if budget is not None:
            budget.ensure_active()
        return validated


async def dispatch_advisory_tool(
    selection: ToolSelectionOutput,
    state: dict,
    *,
    budget: RuntimeBudget | None = None,
    city_id: str | None = None,
    transport: ToolTransport | None = None,
) -> ToolDispatch:
    """Return bounded failure codes while propagating hard runtime limits."""
    budget = budget if budget is not None else get_active_budget()
    try:
        result = await execute_selected_tool(
            selection, state, budget=budget, city_id=city_id, transport=transport,
        )
        return {
            "tool_status": "skipped" if result is None else "completed",
            "tool_name": None if result is None else selection.tool_name,
            "tool_result": result,
            "tool_reason": "not_selected" if result is None else "validated",
        }
    except RuntimeLimitExceeded:
        raise
    except _ToolRejected as error:
        reason: ToolReason = error.reason
    except TimeoutError:
        reason = "timeout"
    except MCPInvalidResponseError:
        reason = "invalid_result"
    except (MCPConnectionError, ConnectionError):
        reason = "connection_error"
    except Exception:
        reason = "execution_error"

    if budget is not None:
        budget.ensure_active()
    return {
        "tool_status": "unavailable",
        "tool_name": None,
        "tool_result": None,
        "tool_reason": reason,
    }


async def execute_selected_tool_safely(
    selection: ToolSelectionOutput,
    state: dict,
    *,
    budget: RuntimeBudget | None = None,
) -> dict:
    """Keep the original advisory graph's result shape."""
    result = await dispatch_advisory_tool(selection, state, budget=budget)
    return {key: result[key] for key in ("tool_status", "tool_result")}
