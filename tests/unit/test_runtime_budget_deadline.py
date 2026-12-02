"""Tests for runtime deadlines and dynamic timeouts."""

import pytest

from citymind.runtime import (
    RuntimeBudget,
    RuntimeLimits,
    RuntimeDeadlineExceeded,
    AgentStepLimitExceeded,
)

@pytest.fixture
def clock(monkeypatch):
    current = [100.0]

    monkeypatch.setattr(
        "citymind.runtime.budget.time.monotonic",
        lambda: current[0],
    )

    return current

def test_initial_elapsed_time(clock):
    budget = RuntimeBudget(RuntimeLimits())

    assert budget.elapsed_seconds() == 0.0

def test_initial_remaining_time(clock):
    budget = RuntimeBudget(RuntimeLimits())

    assert budget.remaining_seconds() == 60.0

@pytest.mark.parametrize(
    "elapsed,expected",
    [
        (0.0, 60.0),
        (10.0, 50.0),
        (30.0, 30.0),
        (59.5, 0.5),
        (60.0, 0.0),
        (90.0, 0.0),
    ],
)
def test_remaining_time(
    clock, elapsed, expected
):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] += elapsed

    assert budget.remaining_seconds() == pytest.approx(
        expected
    )

@pytest.mark.parametrize(
    "elapsed",
    [0.0, 1.0, 30.0, 60.0, 90.0],
)
def test_elapsed_time(clock, elapsed):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] += elapsed

    assert budget.elapsed_seconds() == pytest.approx(
        elapsed
    )

@pytest.mark.parametrize(
    "elapsed,expected",
    [
        (0.0, 10.0),
        (20.0, 10.0),
        (50.0, 10.0),
        (55.0, 5.0),
        (59.0, 1.0),
        (59.9, 0.1),
        (59.999, 0.001),
    ],
)
def test_dynamic_tool_timeout(
    clock, elapsed, expected
):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] += elapsed

    assert budget.tool_timeout() == pytest.approx(
        expected
    )

@pytest.mark.parametrize(
    "requested,expected",
    [
        (1, 1.0),
        (5.0, 5.0),
        (30.0, 30.0),
        (60.0, 60.0),
        (120.0, 60.0),
        (300.0, 60.0),
    ],
)
def test_effective_timeout(
    clock, requested, expected
):
    budget = RuntimeBudget(RuntimeLimits())

    assert budget.effective_timeout(
        requested
    ) == pytest.approx(expected)

@pytest.mark.parametrize(
    "invalid_timeout",
    [
        None,
        True,
        False,
        0,
        -1,
        -0.001,
        float("nan"),
        float("inf"),
        float("-inf"),
        "10",
        [],
        {},
        300.001,
        10**1000,
    ],
)
def test_invalid_requested_timeout(
    clock, invalid_timeout
):
    budget = RuntimeBudget(RuntimeLimits())

    with pytest.raises(
        ValueError,
        match="Invalid requested operation timeout",
    ):
        budget.effective_timeout(invalid_timeout)

    assert not budget.terminated

@pytest.mark.parametrize(
    "elapsed",
    [60.0, 60.001, 100.0],
)
def test_expired_tool_timeout(clock, elapsed):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] += elapsed

    with pytest.raises(RuntimeDeadlineExceeded):
        budget.tool_timeout()

    assert budget.terminated

def test_expired_effective_timeout(clock):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] = 160.0

    with pytest.raises(RuntimeDeadlineExceeded):
        budget.effective_timeout(1.0)

def test_custom_tool_timeout(clock):
    budget = RuntimeBudget(
        RuntimeLimits(
            max_runtime_seconds=30.0,
            tool_timeout_seconds=4.0,
        )
    )

    assert budget.tool_timeout() == 4.0

    clock[0] = 128.0

    assert budget.tool_timeout() == 2.0

def test_deadline_expires_during_timeout_calculation(
    monkeypatch,
):
    readings = iter([
        100.0,
        159.999,
        160.0,
    ])

    monkeypatch.setattr(
        "citymind.runtime.budget.time.monotonic",
        lambda: next(readings),
    )

    budget = RuntimeBudget(RuntimeLimits())

    with pytest.raises(RuntimeDeadlineExceeded):
        budget.tool_timeout()

    assert budget.terminated

def test_terminated_budget_rejects_tool_timeout(clock):
    budget = RuntimeBudget(
        RuntimeLimits(max_agent_steps=1)
    )

    budget.consume_agent_step()

    with pytest.raises(AgentStepLimitExceeded):
        budget.consume_agent_step()

    with pytest.raises(AgentStepLimitExceeded):
        budget.tool_timeout()

def test_terminated_budget_rejects_effective_timeout(
    clock,
):
    budget = RuntimeBudget(
        RuntimeLimits(max_agent_steps=1)
    )

    budget.consume_agent_step()

    with pytest.raises(AgentStepLimitExceeded):
        budget.consume_agent_step()

    with pytest.raises(AgentStepLimitExceeded):
        budget.effective_timeout(5.0)

def test_observation_after_termination(clock):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] = 165.0

    with pytest.raises(RuntimeDeadlineExceeded):
        budget.ensure_active()

    assert budget.elapsed_seconds() == 65.0
    assert budget.remaining_seconds() == 0.0
    assert budget.terminated

def test_first_termination_reason_is_preserved(clock):
    budget = RuntimeBudget(
        RuntimeLimits(max_agent_steps=1)
    )

    budget.consume_agent_step()

    with pytest.raises(AgentStepLimitExceeded):
        budget.consume_agent_step()

    clock[0] = 200.0

    with pytest.raises(AgentStepLimitExceeded):
        budget.tool_timeout()

def test_timeout_calculation_does_not_consume_tool_calls(
    clock,
):
    budget = RuntimeBudget(
        RuntimeLimits(max_tool_calls=1)
    )

    for _ in range(20):
        assert budget.tool_timeout() == 10.0

    budget.consume_tool_call()

    assert not budget.terminated

def test_deadline_is_not_extended_by_success(clock):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] = 150.0

    budget.record_success()

    assert budget.remaining_seconds() == 10.0

    clock[0] = 160.0

    with pytest.raises(RuntimeDeadlineExceeded):
        budget.tool_timeout()
