"""Tests for sticky runtime termination and safe status reporting."""

import json

import pytest

from citymind.runtime import (
    RuntimeBudget,
    RuntimeLimits,
    AgentStepLimitExceeded,
    ToolCallLimitExceeded,
    LLMCallLimitExceeded,
    RetryLimitExceeded,
    TokenBudgetExceeded,
    RuntimeDeadlineExceeded,
    ConsecutiveFailureLimitExceeded,
)


@pytest.fixture
def clock(monkeypatch):
    current = [100.0]

    monkeypatch.setattr(
        "citymind.runtime.budget.time.monotonic",
        lambda: current[0],
    )

    return current


@pytest.fixture
def terminated_budget():
    budget = RuntimeBudget(
        RuntimeLimits(max_agent_steps=1)
    )

    budget.consume_agent_step()

    with pytest.raises(AgentStepLimitExceeded):
        budget.consume_agent_step()

    return budget


def test_initial_termination_reason():
    budget = RuntimeBudget(RuntimeLimits())

    assert budget.termination_reason is None
    assert not budget.terminated


@pytest.mark.parametrize(
    "limits,operation,args,error",
    [
        (
            {"max_agent_steps": 1},
            "consume_agent_step",
            (),
            AgentStepLimitExceeded,
        ),
        (
            {"max_tool_calls": 0},
            "consume_tool_call",
            (),
            ToolCallLimitExceeded,
        ),
        (
            {"max_llm_calls": 0},
            "consume_llm_call",
            (),
            LLMCallLimitExceeded,
        ),
        (
            {"max_retries": 0},
            "consume_retry",
            (),
            RetryLimitExceeded,
        ),
        (
            {"max_total_tokens": 100},
            "reserve_tokens",
            (101,),
            TokenBudgetExceeded,
        ),
        (
            {"max_consecutive_failures": 1},
            "record_failure",
            (),
            ConsecutiveFailureLimitExceeded,
        ),
    ],
)
def test_structured_termination_reason(
    limits, operation, args, error
):
    budget = RuntimeBudget(RuntimeLimits(**limits))

    if operation == "consume_agent_step":
        budget.consume_agent_step()

    with pytest.raises(error):
        getattr(budget, operation)(*args)

    assert budget.terminated
    assert budget.termination_reason == error().to_dict()


def test_termination_reason_is_independent(
    terminated_budget,
):
    first = terminated_budget.termination_reason
    second = terminated_budget.termination_reason

    assert first == second
    assert first is not second


def test_termination_reason_mutation_isolated(
    terminated_budget,
):
    reason = terminated_budget.termination_reason

    reason["code"] = "modified"
    reason["message"] = "modified"
    reason["extra"] = "untrusted"

    assert terminated_budget.termination_reason == (
        AgentStepLimitExceeded().to_dict()
    )


def test_termination_reason_is_json_serializable(
    terminated_budget,
):
    reason = terminated_budget.termination_reason

    assert json.loads(json.dumps(reason)) == reason


def test_termination_reason_has_safe_fields(
    terminated_budget,
):
    assert set(terminated_budget.termination_reason) == {
        "code",
        "message",
    }


def test_termination_reason_is_read_only(
    terminated_budget,
):
    with pytest.raises(AttributeError):
        terminated_budget.termination_reason = None


@pytest.mark.parametrize(
    "elapsed,expected",
    [
        (0.0, False),
        (30.0, False),
        (59.999, False),
        (60.0, True),
        (60.001, True),
        (100.0, True),
    ],
)
def test_deadline_expiration_status(
    clock, elapsed, expected
):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] += elapsed

    assert budget.deadline_expired is expected


def test_deadline_observation_does_not_mutate_state(
    clock,
):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] = 160.0

    assert budget.deadline_expired
    assert not budget.terminated
    assert budget.termination_reason is None


def test_deadline_enforcement_records_reason(clock):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] = 160.0

    with pytest.raises(RuntimeDeadlineExceeded):
        budget.ensure_active()

    assert budget.terminated
    assert budget.deadline_expired

    assert budget.termination_reason == (
        RuntimeDeadlineExceeded().to_dict()
    )


def test_deadline_preserves_first_violation(clock):
    budget = RuntimeBudget(
        RuntimeLimits(max_agent_steps=1)
    )

    budget.consume_agent_step()

    with pytest.raises(AgentStepLimitExceeded):
        budget.consume_agent_step()

    clock[0] = 200.0

    assert budget.deadline_expired

    with pytest.raises(AgentStepLimitExceeded):
        budget.ensure_active()

    assert budget.termination_reason == (
        AgentStepLimitExceeded().to_dict()
    )


@pytest.mark.parametrize(
    "operation,args",
    [
        ("ensure_active", ()),
        ("consume_agent_step", ()),
        ("consume_tool_call", ()),
        ("consume_llm_call", ()),
        ("consume_retry", ()),
        ("record_failure", ()),
        ("record_success", ()),
        ("reserve_tokens", (100,)),
        ("effective_timeout", (5.0,)),
        ("tool_timeout", ()),
    ],
)
def test_all_execution_paths_preserve_termination(
    terminated_budget, operation, args
):
    with pytest.raises(AgentStepLimitExceeded):
        getattr(terminated_budget, operation)(*args)

    assert terminated_budget.terminated

    assert terminated_budget.termination_reason == (
        AgentStepLimitExceeded().to_dict()
    )


def test_new_workflow_has_independent_status(
    terminated_budget,
):
    new_budget = RuntimeBudget(RuntimeLimits())

    assert terminated_budget.terminated
    assert not new_budget.terminated
    assert new_budget.termination_reason is None

    new_budget.consume_agent_step()


def test_accounting_preserves_termination_reason():
    budget = RuntimeBudget(
        RuntimeLimits(
            max_agent_steps=1,
            max_total_tokens=1000,
        )
    )

    reservation = budget.reserve_tokens(400)

    budget.consume_agent_step()

    with pytest.raises(AgentStepLimitExceeded):
        budget.consume_agent_step()

    with pytest.raises(AgentStepLimitExceeded):
        budget.settle_tokens(reservation, 200)

    assert budget.remaining_tokens() == 800

    assert budget.termination_reason == (
        AgentStepLimitExceeded().to_dict()
    )


def test_status_observation_is_repeatable(
    terminated_budget,
):
    expected = AgentStepLimitExceeded().to_dict()

    for _ in range(100):
        assert terminated_budget.terminated
        assert terminated_budget.termination_reason == expected
