"""Tests for atomic runtime resource counters."""

import pytest

from citymind.runtime import (
    RuntimeBudget,
    RuntimeLimits,
    AgentStepLimitExceeded,
    ToolCallLimitExceeded,
    LLMCallLimitExceeded,
    RetryLimitExceeded,
    ConsecutiveFailureLimitExceeded,
    RuntimeDeadlineExceeded,
)


RESOURCE_CASES = [
    (
        "max_agent_steps",
        "consume_agent_step",
        AgentStepLimitExceeded,
    ),
    (
        "max_tool_calls",
        "consume_tool_call",
        ToolCallLimitExceeded,
    ),
    (
        "max_llm_calls",
        "consume_llm_call",
        LLMCallLimitExceeded,
    ),
    (
        "max_retries",
        "consume_retry",
        RetryLimitExceeded,
    ),
]


ZERO_LIMIT_CASES = RESOURCE_CASES[1:]


OPERATIONS = [
    "consume_agent_step",
    "consume_tool_call",
    "consume_llm_call",
    "consume_retry",
    "record_failure",
    "record_success",
]


@pytest.mark.parametrize(
    "limit_name,method_name,error_type",
    RESOURCE_CASES,
)
def test_resource_consumption_within_limit(
    limit_name, method_name, error_type
):
    budget = RuntimeBudget(
        RuntimeLimits(**{limit_name: 2})
    )

    consume = getattr(budget, method_name)

    consume()
    consume()

    assert not budget.terminated


@pytest.mark.parametrize(
    "limit_name,method_name,error_type",
    RESOURCE_CASES,
)
def test_resource_limit_exceeded(
    limit_name, method_name, error_type
):
    budget = RuntimeBudget(
        RuntimeLimits(**{limit_name: 2})
    )

    consume = getattr(budget, method_name)

    consume()
    consume()

    with pytest.raises(error_type):
        consume()

    assert budget.terminated


@pytest.mark.parametrize(
    "limit_name,method_name,error_type",
    ZERO_LIMIT_CASES,
)
def test_zero_resource_limit(
    limit_name, method_name, error_type
):
    budget = RuntimeBudget(
        RuntimeLimits(**{limit_name: 0})
    )

    with pytest.raises(error_type):
        getattr(budget, method_name)()

    assert budget.terminated


@pytest.mark.parametrize(
    "limit_name,method_name,error_type",
    RESOURCE_CASES,
)
def test_resource_limit_is_sticky(
    limit_name, method_name, error_type
):
    budget = RuntimeBudget(
        RuntimeLimits(**{limit_name: 1})
    )

    consume = getattr(budget, method_name)

    consume()

    with pytest.raises(error_type):
        consume()

    with pytest.raises(error_type):
        consume()

    assert budget.terminated


@pytest.mark.parametrize(
    "limit_name,method_name,error_type",
    RESOURCE_CASES,
)
def test_resource_counters_are_isolated(
    limit_name, method_name, error_type
):
    limits = RuntimeLimits(
        **{limit_name: 1}
    )

    first = RuntimeBudget(limits)
    second = RuntimeBudget(limits)

    getattr(first, method_name)()

    with pytest.raises(error_type):
        getattr(first, method_name)()

    getattr(second, method_name)()

    assert first.terminated
    assert not second.terminated


@pytest.mark.parametrize(
    "operation",
    OPERATIONS,
)
def test_all_operations_reject_terminated_budget(
    operation,
):
    budget = RuntimeBudget(
        RuntimeLimits(max_agent_steps=1)
    )

    budget.consume_agent_step()

    with pytest.raises(AgentStepLimitExceeded):
        budget.consume_agent_step()

    with pytest.raises(AgentStepLimitExceeded):
        getattr(budget, operation)()


@pytest.mark.parametrize(
    "operation",
    OPERATIONS,
)
def test_all_operations_enforce_deadline(
    monkeypatch, operation
):
    current = [100.0]

    monkeypatch.setattr(
        "citymind.runtime.budget.time.monotonic",
        lambda: current[0],
    )

    budget = RuntimeBudget(RuntimeLimits())

    current[0] = 160.0

    with pytest.raises(RuntimeDeadlineExceeded):
        getattr(budget, operation)()

    assert budget.terminated


def test_resource_types_are_independent():
    budget = RuntimeBudget(
        RuntimeLimits(
            max_agent_steps=1,
            max_tool_calls=1,
            max_llm_calls=1,
            max_retries=1,
        )
    )

    budget.consume_agent_step()
    budget.consume_tool_call()
    budget.consume_llm_call()
    budget.consume_retry()

    assert not budget.terminated


def test_failures_below_threshold():
    budget = RuntimeBudget(RuntimeLimits())

    budget.record_failure()
    budget.record_failure()

    assert not budget.terminated


def test_failure_threshold_terminates_budget():
    budget = RuntimeBudget(RuntimeLimits())

    budget.record_failure()
    budget.record_failure()

    with pytest.raises(
        ConsecutiveFailureLimitExceeded
    ):
        budget.record_failure()

    assert budget.terminated


def test_success_resets_consecutive_failures():
    budget = RuntimeBudget(RuntimeLimits())

    for _ in range(10):
        budget.record_failure()
        budget.record_failure()
        budget.record_success()

    assert not budget.terminated


def test_success_cannot_revive_terminated_budget():
    budget = RuntimeBudget(
        RuntimeLimits(
            max_consecutive_failures=1
        )
    )

    with pytest.raises(
        ConsecutiveFailureLimitExceeded
    ):
        budget.record_failure()

    with pytest.raises(
        ConsecutiveFailureLimitExceeded
    ):
        budget.record_success()

    assert budget.terminated


def test_single_failure_limit():
    budget = RuntimeBudget(
        RuntimeLimits(
            max_consecutive_failures=1
        )
    )

    with pytest.raises(
        ConsecutiveFailureLimitExceeded
    ):
        budget.record_failure()


def test_success_does_not_reset_resource_counters():
    budget = RuntimeBudget(
        RuntimeLimits(max_tool_calls=1)
    )

    budget.consume_tool_call()
    budget.record_success()

    with pytest.raises(ToolCallLimitExceeded):
        budget.consume_tool_call()


def test_success_does_not_reset_retry_budget():
    budget = RuntimeBudget(
        RuntimeLimits(max_retries=1)
    )

    budget.consume_retry()
    budget.record_success()

    with pytest.raises(RetryLimitExceeded):
        budget.consume_retry()
