"""Tests for CITYMIND runtime budget management."""

from dataclasses import FrozenInstanceError

import pytest

from citymind.runtime import (
    RuntimeBudget,
    RuntimeLimits,
    RuntimeConfigurationError,
    RuntimeDeadlineExceeded,
)


@pytest.fixture
def clock(monkeypatch):
    """Deterministic monotonic clock."""

    current = [100.0]

    monkeypatch.setattr(
        "citymind.runtime.budget.time.monotonic",
        lambda: current[0],
    )

    return current


def test_budget_initialization():
    limits = RuntimeLimits()
    budget = RuntimeBudget(limits)

    assert budget.limits == limits
    assert not budget.terminated


def test_budget_preserves_limits():
    limits = RuntimeLimits(max_agent_steps=5)
    budget = RuntimeBudget(limits)

    assert budget.limits is limits


def test_budget_limits_are_immutable():
    budget = RuntimeBudget(RuntimeLimits())

    with pytest.raises(FrozenInstanceError):
        budget.limits.max_agent_steps = 100


def test_budget_limits_cannot_be_replaced():
    budget = RuntimeBudget(RuntimeLimits())

    with pytest.raises(AttributeError):
        budget.limits = RuntimeLimits()


@pytest.mark.parametrize(
    "invalid_limits",
    [None, {}, [], True, 10, "invalid"],
)
def test_budget_rejects_invalid_configuration(
    invalid_limits,
):
    with pytest.raises(RuntimeConfigurationError):
        RuntimeBudget(invalid_limits)


def test_new_budget_is_active(clock):
    budget = RuntimeBudget(RuntimeLimits())

    budget.ensure_active()

    assert not budget.terminated


def test_budget_active_before_deadline(clock):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] = 159.999

    budget.ensure_active()

    assert not budget.terminated


def test_budget_terminates_at_exact_deadline(clock):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] = 160.0

    with pytest.raises(RuntimeDeadlineExceeded):
        budget.ensure_active()

    assert budget.terminated


def test_budget_terminates_after_deadline(clock):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] = 200.0

    with pytest.raises(RuntimeDeadlineExceeded):
        budget.ensure_active()

    assert budget.terminated


def test_termination_is_sticky(clock):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] = 160.0

    with pytest.raises(RuntimeDeadlineExceeded):
        budget.ensure_active()

    clock[0] = 101.0

    with pytest.raises(RuntimeDeadlineExceeded):
        budget.ensure_active()

    assert budget.terminated


def test_workflow_budget_isolation(clock):
    limits = RuntimeLimits()

    budget_a = RuntimeBudget(limits)

    clock[0] = 130.0

    budget_b = RuntimeBudget(limits)

    clock[0] = 160.0

    with pytest.raises(RuntimeDeadlineExceeded):
        budget_a.ensure_active()

    budget_b.ensure_active()

    assert budget_a.terminated
    assert not budget_b.terminated


def test_custom_runtime_deadline(clock):
    limits = RuntimeLimits(
        max_runtime_seconds=5.0,
        tool_timeout_seconds=2.0,
    )

    budget = RuntimeBudget(limits)

    clock[0] = 104.999
    budget.ensure_active()

    clock[0] = 105.0

    with pytest.raises(RuntimeDeadlineExceeded):
        budget.ensure_active()


def test_repeated_termination_raises_fresh_exception(
    clock,
):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] = 160.0

    with pytest.raises(RuntimeDeadlineExceeded) as first:
        budget.ensure_active()

    with pytest.raises(RuntimeDeadlineExceeded) as second:
        budget.ensure_active()

    assert first.value is not second.value
    assert first.value.to_dict() == second.value.to_dict()
