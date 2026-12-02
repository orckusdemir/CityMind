"""Runtime enforcement at graph invocation boundaries."""

import asyncio

from citymind.audit.lifecycle import audit_scope
from citymind.audit.schemas import AuditComponent

from citymind.runtime.context import (
    active_runtime,
    create_runtime_context,
)
from citymind.runtime.config import RuntimeLimits


class RuntimeGraph:
    """Create an isolated runtime for every graph invocation."""

    def __init__(
        self,
        graph,
        *,
        limits: RuntimeLimits | None = None,
    ):
        self._graph = graph
        self._limits = limits

    def invoke(self, input, config=None, **kwargs):
        if "context" in kwargs:
            raise ValueError(
                "External runtime context is not allowed"
            )

        context = create_runtime_context(self._limits)
        budget = context.budget
        token = active_runtime.set(context)

        try:
            with audit_scope(
                AuditComponent.WORKFLOW,
                correlation_id=context.correlation_id,
            ):
                budget.ensure_active()

                result = self._graph.invoke(
                    input,
                    config=config,
                    **kwargs,
                )

                budget.ensure_active()
                return result

        finally:
            active_runtime.reset(token)

    async def ainvoke(self, input, config=None, **kwargs):
        if "context" in kwargs:
            raise ValueError(
                "External runtime context is not allowed"
            )

        context = create_runtime_context(self._limits)
        budget = context.budget
        token = active_runtime.set(context)

        try:
            with audit_scope(
                AuditComponent.WORKFLOW,
                correlation_id=context.correlation_id,
            ):
                budget.ensure_active()

                timeout = budget.effective_timeout(
                    budget.limits.max_runtime_seconds
                )

                try:
                    result = await asyncio.wait_for(
                        self._graph.ainvoke(
                            input,
                            config=config,
                            **kwargs,
                        ),
                        timeout=timeout,
                    )

                except TimeoutError:
                    budget.ensure_active()
                    raise

                budget.ensure_active()
                return result

        finally:
            active_runtime.reset(token)

    def stream(self, input, config=None, **kwargs):
        """Stream graph events with runtime enforcement."""

        if "context" in kwargs:
            raise ValueError(
                "External runtime context is not allowed"
            )

        context = create_runtime_context(self._limits)
        budget = context.budget

        with audit_scope(
            AuditComponent.WORKFLOW,
            correlation_id=context.correlation_id,
        ):
            iterator = self._graph.stream(
                input,
                config=config,
                **kwargs,
            )

            try:
                while True:
                    token = active_runtime.set(context)

                    try:
                        budget.ensure_active()
                        event = next(iterator)
                        budget.ensure_active()

                    except StopIteration:
                        return

                    finally:
                        active_runtime.reset(token)

                    yield event

            finally:
                token = active_runtime.set(context)

                try:
                    iterator.close()
                finally:
                    active_runtime.reset(token)

    async def astream(self, input, config=None, **kwargs):
        """Stream async graph events with runtime enforcement."""

        if "context" in kwargs:
            raise ValueError(
                "External runtime context is not allowed"
            )

        context = create_runtime_context(self._limits)
        budget = context.budget

        with audit_scope(
            AuditComponent.WORKFLOW,
            correlation_id=context.correlation_id,
        ):
            iterator = self._graph.astream(
                input,
                config=config,
                **kwargs,
            )

            try:
                while True:
                    token = active_runtime.set(context)

                    try:
                        timeout = budget.effective_timeout(
                            budget.limits.max_runtime_seconds
                        )

                        event = await asyncio.wait_for(
                            anext(iterator),
                            timeout=timeout,
                        )

                        budget.ensure_active()

                    except StopAsyncIteration:
                        return

                    except TimeoutError:
                        budget.ensure_active()
                        raise

                    finally:
                        active_runtime.reset(token)

                    yield event

            finally:
                token = active_runtime.set(context)

                try:
                    await iterator.aclose()
                finally:
                    active_runtime.reset(token)

    def get_graph(self, *args, **kwargs):
        """Preserve graph visualization support."""
        return self._graph.get_graph(*args, **kwargs)
