"""CITYMIND Agent Execution Wrapper.

Validates agent contracts and enforces workflow
runtime budgets when supplied by the orchestrator.
"""

from citymind.runtime.outcomes import record_node_outcome

from citymind.runtime.context import get_active_budget

import asyncio

from citymind.audit.lifecycle import audited_operation
from citymind.audit.schemas import AuditComponent

from collections.abc import Callable
from copy import deepcopy
from typing import Any

from citymind.agents.contracts import (
    validate_agent_inputs,
    validate_agent_outputs,
)
from citymind.runtime import RuntimeBudget


@audited_operation(AuditComponent.AGENT)
def execute_agent(
    agent_name: str,
    agent_function: Callable[
        [dict[str, Any]],
        dict[str, Any],
    ],
    state: dict[str, Any],
    *,
    budget: RuntimeBudget | None = None,
) -> dict[str, Any]:
    """Execute a synchronous agent with runtime enforcement."""

    if budget is None:
        budget = get_active_budget()

    if budget is not None:
        budget.ensure_active()

    validate_agent_inputs(agent_name, state)

    isolated_state = deepcopy(state)

    if budget is not None:
        budget.consume_agent_step()

    result = agent_function(isolated_state)

    if budget is not None:
        budget.ensure_active()

    validate_agent_outputs(agent_name, result)

    if budget is not None:
        budget.ensure_active()

    if budget is not None:
        record_node_outcome(budget, result)

    return result


@audited_operation(AuditComponent.AGENT)
async def execute_async_agent(
    agent_name: str,
    agent_function,
    state: dict[str, Any],
    *,
    budget: RuntimeBudget | None = None,
) -> dict[str, Any]:
    """Execute an asynchronous agent with runtime enforcement."""

    if budget is None:
        budget = get_active_budget()

    if budget is not None:
        budget.ensure_active()

    validate_agent_inputs(agent_name, state)

    isolated_state = deepcopy(state)

    if budget is None:
        result = await agent_function(isolated_state)

    else:
        budget.consume_agent_step()

        timeout = budget.effective_timeout(
            budget.limits.max_runtime_seconds
        )

        try:
            result = await asyncio.wait_for(
                agent_function(isolated_state),
                timeout=timeout,
            )

        except TimeoutError:
            budget.ensure_active()
            raise

        budget.ensure_active()

    validate_agent_outputs(agent_name, result)

    if budget is not None:
        budget.ensure_active()

    if budget is not None:
        record_node_outcome(budget, result)

    return result
