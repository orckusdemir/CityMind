"""Tests for secure runtime token accounting."""

import pytest

from citymind.runtime import (
    RuntimeBudget,
    RuntimeLimits,
    TokenBudgetExceeded,
    AgentStepLimitExceeded,
    RuntimeDeadlineExceeded,
)


@pytest.fixture
def budget():
    return RuntimeBudget(
        RuntimeLimits(max_total_tokens=1000)
    )


def test_initial_token_budget(budget):
    assert budget.remaining_tokens() == 1000


@pytest.mark.parametrize(
    "amount",
    [1, 100, 500, 999, 1000],
)
def test_valid_reservation(budget, amount):
    reservation = budget.reserve_tokens(amount)

    assert isinstance(reservation, str)
    assert reservation
    assert budget.remaining_tokens() == 1000 - amount
    assert not budget.terminated


@pytest.mark.parametrize(
    "amount",
    [
        None,
        True,
        False,
        0,
        -1,
        1.0,
        1.5,
        "100",
        [],
        {},
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_reservation(budget, amount):
    with pytest.raises(ValueError):
        budget.reserve_tokens(amount)

    assert budget.remaining_tokens() == 1000
    assert not budget.terminated


@pytest.mark.parametrize(
    "amount",
    [
        1001,
        10000,
        pytest.param(10**1000, id="huge-integer"),
    ],
)
def test_excessive_reservation(budget, amount):
    with pytest.raises(TokenBudgetExceeded):
        budget.reserve_tokens(amount)

    assert budget.terminated
    assert budget.remaining_tokens() == 1000


def test_multiple_reservations(budget):
    first = budget.reserve_tokens(300)
    second = budget.reserve_tokens(400)

    assert first != second
    assert budget.remaining_tokens() == 300


def test_reservations_cannot_oversubscribe(budget):
    budget.reserve_tokens(600)

    with pytest.raises(TokenBudgetExceeded):
        budget.reserve_tokens(401)

    assert budget.terminated
    assert budget.remaining_tokens() == 400


def test_exact_budget_reservation(budget):
    budget.reserve_tokens(1000)

    assert budget.remaining_tokens() == 0
    assert not budget.terminated

    with pytest.raises(TokenBudgetExceeded):
        budget.reserve_tokens(1)


@pytest.mark.parametrize(
    "actual",
    [0, 1, 100, 250, 400],
)
def test_settlement_returns_unused_tokens(
    budget, actual
):
    reservation = budget.reserve_tokens(400)

    budget.settle_tokens(reservation, actual)

    assert budget.remaining_tokens() == 1000 - actual
    assert not budget.terminated


@pytest.mark.parametrize(
    "actual",
    [
        None,
        True,
        False,
        -1,
        1.0,
        1.5,
        "100",
        [],
        {},
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_actual_usage_preserves_reservation(
    budget, actual
):
    reservation = budget.reserve_tokens(400)

    with pytest.raises(ValueError):
        budget.settle_tokens(reservation, actual)

    assert budget.remaining_tokens() == 600
    assert not budget.terminated

    budget.settle_tokens(reservation, 200)

    assert budget.remaining_tokens() == 800


def test_duplicate_settlement_rejected(budget):
    reservation = budget.reserve_tokens(400)

    budget.settle_tokens(reservation, 200)

    with pytest.raises(ValueError):
        budget.settle_tokens(reservation, 0)

    assert budget.remaining_tokens() == 800


@pytest.mark.parametrize(
    "reservation_id",
    [None, True, 123, "", "unknown", [], {}],
)
def test_unknown_reservation_rejected(
    budget, reservation_id
):
    budget.reserve_tokens(400)

    with pytest.raises(ValueError):
        budget.settle_tokens(reservation_id, 100)

    assert budget.remaining_tokens() == 600


def test_cross_workflow_reservation_rejected():
    limits = RuntimeLimits(max_total_tokens=1000)

    first = RuntimeBudget(limits)
    second = RuntimeBudget(limits)

    reservation = first.reserve_tokens(400)

    with pytest.raises(ValueError):
        second.settle_tokens(reservation, 100)

    assert first.remaining_tokens() == 600
    assert second.remaining_tokens() == 1000


def test_out_of_order_settlement(budget):
    first = budget.reserve_tokens(300)
    second = budget.reserve_tokens(400)

    budget.settle_tokens(second, 200)
    assert budget.remaining_tokens() == 500

    budget.settle_tokens(first, 100)
    assert budget.remaining_tokens() == 700


def test_forfeit_charges_full_reservation(budget):
    reservation = budget.reserve_tokens(400)

    budget.forfeit_tokens(reservation)

    assert budget.remaining_tokens() == 600
    assert not budget.terminated


def test_duplicate_forfeit_rejected(budget):
    reservation = budget.reserve_tokens(400)

    budget.forfeit_tokens(reservation)

    with pytest.raises(ValueError):
        budget.forfeit_tokens(reservation)

    assert budget.remaining_tokens() == 600


def test_forfeit_after_settlement_rejected(budget):
    reservation = budget.reserve_tokens(400)

    budget.settle_tokens(reservation, 100)

    with pytest.raises(ValueError):
        budget.forfeit_tokens(reservation)

    assert budget.remaining_tokens() == 900


def test_settlement_after_forfeit_rejected(budget):
    reservation = budget.reserve_tokens(400)

    budget.forfeit_tokens(reservation)

    with pytest.raises(ValueError):
        budget.settle_tokens(reservation, 100)

    assert budget.remaining_tokens() == 600


def test_provider_overrun_terminates_budget(budget):
    reservation = budget.reserve_tokens(400)

    with pytest.raises(TokenBudgetExceeded):
        budget.settle_tokens(reservation, 401)

    assert budget.terminated
    assert budget.remaining_tokens() == 599


def test_provider_overrun_beyond_total_budget(budget):
    reservation = budget.reserve_tokens(400)

    with pytest.raises(TokenBudgetExceeded):
        budget.settle_tokens(reservation, 1500)

    assert budget.terminated
    assert budget.remaining_tokens() == 0


def test_token_violation_blocks_other_resources(budget):
    with pytest.raises(TokenBudgetExceeded):
        budget.reserve_tokens(1001)

    with pytest.raises(TokenBudgetExceeded):
        budget.consume_agent_step()

    with pytest.raises(TokenBudgetExceeded):
        budget.consume_tool_call()

    with pytest.raises(TokenBudgetExceeded):
        budget.consume_llm_call()


def test_terminated_budget_rejects_new_reservation(
    budget,
):
    with pytest.raises(TokenBudgetExceeded):
        budget.reserve_tokens(1001)

    with pytest.raises(TokenBudgetExceeded):
        budget.reserve_tokens(1)


def test_settlement_after_termination():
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

    with pytest.raises(ValueError):
        budget.settle_tokens(reservation, 200)


def test_overrun_preserves_first_termination_reason():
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
        budget.settle_tokens(reservation, 500)

    assert budget.remaining_tokens() == 500


def test_forfeit_after_termination(budget):
    reservation = budget.reserve_tokens(400)

    with pytest.raises(TokenBudgetExceeded):
        budget.reserve_tokens(1001)

    with pytest.raises(TokenBudgetExceeded):
        budget.forfeit_tokens(reservation)

    assert budget.remaining_tokens() == 600

    with pytest.raises(ValueError):
        budget.forfeit_tokens(reservation)


def test_deadline_blocks_new_reservation(monkeypatch):
    current = [100.0]

    monkeypatch.setattr(
        "citymind.runtime.budget.time.monotonic",
        lambda: current[0],
    )

    budget = RuntimeBudget(RuntimeLimits())

    current[0] = 160.0

    with pytest.raises(RuntimeDeadlineExceeded):
        budget.reserve_tokens(100)


def test_settlement_after_deadline(monkeypatch):
    current = [100.0]

    monkeypatch.setattr(
        "citymind.runtime.budget.time.monotonic",
        lambda: current[0],
    )

    budget = RuntimeBudget(
        RuntimeLimits(max_total_tokens=1000)
    )

    reservation = budget.reserve_tokens(400)

    current[0] = 160.0

    with pytest.raises(RuntimeDeadlineExceeded):
        budget.settle_tokens(reservation, 200)

    assert budget.remaining_tokens() == 800
    assert budget.terminated


def test_success_does_not_reset_token_usage(budget):
    reservation = budget.reserve_tokens(400)

    budget.settle_tokens(reservation, 300)
    budget.record_success()

    assert budget.remaining_tokens() == 700


def test_token_reservation_does_not_consume_llm_calls():
    budget = RuntimeBudget(
        RuntimeLimits(max_llm_calls=1)
    )

    reservation = budget.reserve_tokens(100)
    budget.settle_tokens(reservation, 50)

    budget.consume_llm_call()

    assert not budget.terminated


def test_remaining_tokens_observation_is_read_only(
    budget,
):
    budget.reserve_tokens(400)

    for _ in range(20):
        assert budget.remaining_tokens() == 600

    assert not budget.terminated
