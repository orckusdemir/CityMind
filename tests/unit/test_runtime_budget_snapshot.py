"""Tests for safe and consistent runtime snapshots."""

import json

import pytest

from citymind.runtime import (
    RuntimeBudget,
    RuntimeLimits,
    AgentStepLimitExceeded,
    RuntimeDeadlineExceeded,
    TokenBudgetExceeded,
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
def budget():
    return RuntimeBudget(RuntimeLimits())


def test_initial_snapshot(budget):
    snapshot = budget.snapshot()

    assert snapshot["agent_steps"] == 0
    assert snapshot["tool_calls"] == 0
    assert snapshot["llm_calls"] == 0
    assert snapshot["retries"] == 0
    assert snapshot["consecutive_failures"] == 0
    assert snapshot["total_tokens"] == 0
    assert snapshot["reserved_tokens"] == 0
    assert snapshot["remaining_tokens"] == 16000
    assert snapshot["active_token_reservations"] == 0
    assert snapshot["terminated"] is False
    assert snapshot["termination_reason"] is None
    assert snapshot["deadline_expired"] is False


def test_snapshot_schema(budget):
    assert set(budget.snapshot()) == {
        "terminated",
        "termination_reason",
        "deadline_expired",
        "elapsed_seconds",
        "remaining_seconds",
        "agent_steps",
        "tool_calls",
        "llm_calls",
        "retries",
        "consecutive_failures",
        "total_tokens",
        "reserved_tokens",
        "remaining_tokens",
        "active_token_reservations",
        "limits",
    }


def test_snapshot_json_serializable(budget):
    snapshot = budget.snapshot()

    encoded = json.dumps(snapshot, allow_nan=False)

    assert json.loads(encoded) == snapshot


@pytest.mark.parametrize(
    "operation,field",
    [
        ("consume_agent_step", "agent_steps"),
        ("consume_tool_call", "tool_calls"),
        ("consume_llm_call", "llm_calls"),
        ("consume_retry", "retries"),
        ("record_failure", "consecutive_failures"),
    ],
)
def test_snapshot_resource_counters(
    budget, operation, field
):
    getattr(budget, operation)()

    assert budget.snapshot()[field] == 1


def test_snapshot_success_resets_failures(budget):
    budget.record_failure()
    budget.record_success()

    assert budget.snapshot()["consecutive_failures"] == 0


def test_snapshot_token_reservation(budget):
    budget.reserve_tokens(1000)

    snapshot = budget.snapshot()

    assert snapshot["total_tokens"] == 0
    assert snapshot["reserved_tokens"] == 1000
    assert snapshot["remaining_tokens"] == 15000
    assert snapshot["active_token_reservations"] == 1


def test_snapshot_token_settlement(budget):
    reservation = budget.reserve_tokens(1000)

    budget.settle_tokens(reservation, 600)

    snapshot = budget.snapshot()

    assert snapshot["total_tokens"] == 600
    assert snapshot["reserved_tokens"] == 0
    assert snapshot["remaining_tokens"] == 15400
    assert snapshot["active_token_reservations"] == 0


def test_snapshot_forfeited_tokens(budget):
    reservation = budget.reserve_tokens(1000)

    budget.forfeit_tokens(reservation)

    snapshot = budget.snapshot()

    assert snapshot["total_tokens"] == 1000
    assert snapshot["reserved_tokens"] == 0
    assert snapshot["remaining_tokens"] == 15000
    assert snapshot["active_token_reservations"] == 0


def test_snapshot_multiple_reservations(budget):
    first = budget.reserve_tokens(1000)
    budget.reserve_tokens(2000)

    budget.settle_tokens(first, 600)

    snapshot = budget.snapshot()

    assert snapshot["total_tokens"] == 600
    assert snapshot["reserved_tokens"] == 2000
    assert snapshot["remaining_tokens"] == 13400
    assert snapshot["active_token_reservations"] == 1


@pytest.mark.parametrize(
    "elapsed,remaining,expired",
    [
        (0.0, 60.0, False),
        (10.0, 50.0, False),
        (30.0, 30.0, False),
        (59.5, 0.5, False),
        (60.0, 0.0, True),
        (90.0, 0.0, True),
    ],
)
def test_snapshot_deadline_consistency(
    clock, elapsed, remaining, expired
):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] += elapsed

    snapshot = budget.snapshot()

    assert snapshot["elapsed_seconds"] == pytest.approx(
        elapsed
    )

    assert snapshot["remaining_seconds"] == pytest.approx(
        remaining
    )

    assert snapshot["deadline_expired"] is expired


def test_snapshot_does_not_trigger_termination(clock):
    budget = RuntimeBudget(RuntimeLimits())

    clock[0] = 160.0

    snapshot = budget.snapshot()

    assert snapshot["deadline_expired"] is True
    assert snapshot["terminated"] is False
    assert snapshot["termination_reason"] is None

    with pytest.raises(RuntimeDeadlineExceeded):
        budget.ensure_active()

    assert budget.snapshot()["terminated"] is True


def test_snapshot_termination_reason():
    budget = RuntimeBudget(
        RuntimeLimits(max_agent_steps=1)
    )

    budget.consume_agent_step()

    with pytest.raises(AgentStepLimitExceeded):
        budget.consume_agent_step()

    snapshot = budget.snapshot()

    assert snapshot["terminated"] is True
    assert snapshot["agent_steps"] == 1

    assert snapshot["termination_reason"] == (
        AgentStepLimitExceeded().to_dict()
    )


def test_snapshot_token_overrun():
    budget = RuntimeBudget(
        RuntimeLimits(max_total_tokens=1000)
    )

    reservation = budget.reserve_tokens(400)

    with pytest.raises(TokenBudgetExceeded):
        budget.settle_tokens(reservation, 1500)

    snapshot = budget.snapshot()

    assert snapshot["terminated"] is True
    assert snapshot["total_tokens"] == 1500
    assert snapshot["reserved_tokens"] == 0
    assert snapshot["remaining_tokens"] == 0


def test_snapshot_top_level_mutation_isolated(budget):
    snapshot = budget.snapshot()

    snapshot["agent_steps"] = 999
    snapshot["terminated"] = True

    current = budget.snapshot()

    assert current["agent_steps"] == 0
    assert current["terminated"] is False


def test_snapshot_nested_limits_mutation_isolated(budget):
    snapshot = budget.snapshot()

    snapshot["limits"]["max_agent_steps"] = 999

    assert budget.snapshot()["limits"]["max_agent_steps"] == 10
    assert budget.limits.max_agent_steps == 10


def test_snapshot_nested_reason_mutation_isolated():
    budget = RuntimeBudget(
        RuntimeLimits(max_tool_calls=0)
    )

    from citymind.runtime import ToolCallLimitExceeded

    with pytest.raises(ToolCallLimitExceeded):
        budget.consume_tool_call()

    snapshot = budget.snapshot()

    snapshot["termination_reason"]["code"] = "modified"

    assert budget.snapshot()["termination_reason"] == (
        ToolCallLimitExceeded().to_dict()
    )


def test_snapshot_does_not_expose_reservation_ids(budget):
    reservation = budget.reserve_tokens(1000)

    encoded = json.dumps(budget.snapshot())

    assert reservation not in encoded


def test_snapshot_workflow_isolation():
    first = RuntimeBudget(RuntimeLimits())
    second = RuntimeBudget(RuntimeLimits())

    first.consume_agent_step()
    first.reserve_tokens(1000)

    assert first.snapshot()["agent_steps"] == 1
    assert second.snapshot()["agent_steps"] == 0

    assert first.snapshot()["reserved_tokens"] == 1000
    assert second.snapshot()["reserved_tokens"] == 0


def test_snapshot_does_not_consume_resources(clock):
    budget = RuntimeBudget(RuntimeLimits())

    before = budget.snapshot()

    for _ in range(100):
        assert budget.snapshot() == before

    assert budget.snapshot() == before


def test_snapshot_custom_limits():
    limits = RuntimeLimits(
        max_agent_steps=20,
        max_tool_calls=30,
        max_llm_calls=10,
        max_runtime_seconds=120.0,
        tool_timeout_seconds=15.0,
        max_retries=3,
        max_total_tokens=32000,
        max_consecutive_failures=5,
    )

    snapshot = RuntimeBudget(limits).snapshot()

    assert snapshot["limits"] == {
        "max_agent_steps": 20,
        "max_tool_calls": 30,
        "max_llm_calls": 10,
        "max_runtime_seconds": 120.0,
        "tool_timeout_seconds": 15.0,
        "max_retries": 3,
        "max_total_tokens": 32000,
        "max_consecutive_failures": 5,
    }


def test_snapshot_uses_single_clock_read(monkeypatch):
    readings = iter([100.0, 125.0])

    monkeypatch.setattr(
        "citymind.runtime.budget.time.monotonic",
        lambda: next(readings),
    )

    budget = RuntimeBudget(RuntimeLimits())

    snapshot = budget.snapshot()

    assert snapshot["elapsed_seconds"] == 25.0
    assert snapshot["remaining_seconds"] == 35.0
    assert snapshot["deadline_expired"] is False
