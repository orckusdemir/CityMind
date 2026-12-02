"""Runtime enforcement for graph nodes."""

from citymind.runtime.outcomes import record_node_outcome

import asyncio

from citymind.audit.lifecycle import audited_operation
from citymind.audit.schemas import AuditComponent
import inspect
from functools import wraps

from citymind.runtime.context import get_active_budget


def runtime_node(function):
    """Apply runtime limits to synchronous or async nodes."""

    if inspect.iscoroutinefunction(function):

        @wraps(function)
        async def async_wrapper(state):
            budget = get_active_budget()

            if budget is None:
                return await function(state)

            budget.consume_agent_step()

            timeout = budget.effective_timeout(
                budget.limits.max_runtime_seconds
            )

            try:
                result = await asyncio.wait_for(
                    function(state),
                    timeout=timeout,
                )
            except TimeoutError:
                budget.ensure_active()
                raise

            budget.ensure_active()
            if budget is not None:
                record_node_outcome(budget, result)

            return result

        return audited_operation(
            AuditComponent.AGENT
        )(async_wrapper)

    @wraps(function)
    def sync_wrapper(state):
        budget = get_active_budget()

        if budget is None:
            return function(state)

        budget.consume_agent_step()

        result = function(state)

        budget.ensure_active()

        if budget is not None:
            record_node_outcome(budget, result)

        return result

    return audited_operation(
        AuditComponent.AGENT
    )(sync_wrapper)
