"""Concurrency security tests for runtime resource budgets."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from citymind.runtime import (
    RuntimeBudget,
    RuntimeLimits,
    RuntimeLimitExceeded,
    AgentStepLimitExceeded,
    ToolCallLimitExceeded,
    LLMCallLimitExceeded,
    RetryLimitExceeded,
    TokenBudgetExceeded,
)


def run_concurrently(operation, workers=16):
    """Start competing operations at the same barrier."""
    barrier = Barrier(workers, timeout=10)

    def worker(index):
        barrier.wait()
        return operation(index)

    with ThreadPoolExecutor(
        max_workers=workers
    ) as executor:
        futures = [
            executor.submit(worker, index)
            for index in range(workers)
        ]

        return [
            future.result(timeout=10)
            for future in futures
        ]


@pytest.mark.parametrize(
    "operation,field,limits,error",
    [
        (
            "consume_agent_step",
            "agent_steps",
            {"max_agent_steps": 5},
            AgentStepLimitExceeded,
        ),
        (
            "consume_tool_call",
            "tool_calls",
            {"max_tool_calls": 5},
            ToolCallLimitExceeded,
        ),
        (
            "consume_llm_call",
            "llm_calls",
            {"max_llm_calls": 5},
            LLMCallLimitExceeded,
        ),
        (
            "consume_retry",
            "retries",
            {"max_retries": 5},
            RetryLimitExceeded,
        ),
    ],
)
def test_concurrent_resource_limits(
    operation, field, limits, error
):
    budget = RuntimeBudget(RuntimeLimits(**limits))

    def execute(_):
        try:
            getattr(budget, operation)()
            return "allowed"
        except error:
            return "blocked"

    results = run_concurrently(execute)

    assert results.count("allowed") == 5
    assert results.count("blocked") == 11

    snapshot = budget.snapshot()

    assert snapshot[field] == 5
    assert snapshot["terminated"] is True
    assert snapshot["termination_reason"] == (
        error().to_dict()
    )


@pytest.mark.parametrize(
    "workers,amount,expected",
    [
        (8, 250, 4),
        (16, 100, 10),
        (16, 300, 3),
        (16, 1000, 1),
    ],
)
def test_concurrent_token_reservations(
    workers, amount, expected
):
    budget = RuntimeBudget(
        RuntimeLimits(max_total_tokens=1000)
    )

    def reserve(_):
        try:
            return budget.reserve_tokens(amount)
        except TokenBudgetExceeded:
            return None

    results = run_concurrently(
        reserve, workers=workers
    )

    reservations = [
        result for result in results
        if result is not None
    ]

    assert len(reservations) == expected
    assert len(set(reservations)) == expected

    snapshot = budget.snapshot()

    assert snapshot["reserved_tokens"] == (
        expected * amount
    )

    assert snapshot["active_token_reservations"] == expected

    assert snapshot["remaining_tokens"] == (
        1000 - expected * amount
    )

    assert snapshot["terminated"] is True


def test_concurrent_duplicate_settlement():
    budget = RuntimeBudget(
        RuntimeLimits(max_total_tokens=1000)
    )

    reservation = budget.reserve_tokens(400)

    def settle(_):
        try:
            budget.settle_tokens(reservation, 200)
            return "settled"
        except ValueError:
            return "rejected"

    results = run_concurrently(settle)

    assert results.count("settled") == 1
    assert results.count("rejected") == 15

    snapshot = budget.snapshot()

    assert snapshot["total_tokens"] == 200
    assert snapshot["reserved_tokens"] == 0
    assert snapshot["remaining_tokens"] == 800
    assert snapshot["active_token_reservations"] == 0


def test_concurrent_duplicate_forfeit():
    budget = RuntimeBudget(
        RuntimeLimits(max_total_tokens=1000)
    )

    reservation = budget.reserve_tokens(400)

    def forfeit(_):
        try:
            budget.forfeit_tokens(reservation)
            return "forfeited"
        except ValueError:
            return "rejected"

    results = run_concurrently(forfeit)

    assert results.count("forfeited") == 1
    assert results.count("rejected") == 15

    snapshot = budget.snapshot()

    assert snapshot["total_tokens"] == 400
    assert snapshot["reserved_tokens"] == 0
    assert snapshot["remaining_tokens"] == 600


def test_concurrent_settlement_and_forfeit():
    budget = RuntimeBudget(
        RuntimeLimits(max_total_tokens=1000)
    )

    reservation = budget.reserve_tokens(400)

    def execute(index):
        try:
            if index % 2 == 0:
                budget.settle_tokens(reservation, 200)
                return "settled"

            budget.forfeit_tokens(reservation)
            return "forfeited"

        except ValueError:
            return "rejected"

    results = run_concurrently(execute)

    assert results.count("rejected") == 15

    assert (
        results.count("settled")
        + results.count("forfeited")
    ) == 1

    snapshot = budget.snapshot()

    expected = (
        200 if "settled" in results else 400
    )

    assert snapshot["total_tokens"] == expected
    assert snapshot["reserved_tokens"] == 0
    assert snapshot["remaining_tokens"] == 1000 - expected


def test_concurrent_independent_settlements():
    budget = RuntimeBudget(
        RuntimeLimits(max_total_tokens=16000)
    )

    reservations = [
        budget.reserve_tokens(500)
        for _ in range(16)
    ]

    def settle(index):
        budget.settle_tokens(
            reservations[index],
            300,
        )

    run_concurrently(settle)

    snapshot = budget.snapshot()

    assert snapshot["total_tokens"] == 4800
    assert snapshot["reserved_tokens"] == 0
    assert snapshot["remaining_tokens"] == 11200
    assert snapshot["active_token_reservations"] == 0
    assert not snapshot["terminated"]


def test_concurrent_snapshot_consistency():
    budget = RuntimeBudget(
        RuntimeLimits(max_total_tokens=16000)
    )

    def execute(index):
        for _ in range(20):
            if index < 8:
                reservation = budget.reserve_tokens(10)
                budget.settle_tokens(reservation, 5)

            snapshot = budget.snapshot()

            assert snapshot["total_tokens"] >= 0
            assert snapshot["reserved_tokens"] >= 0
            assert snapshot["remaining_tokens"] >= 0

            assert (
                snapshot["total_tokens"]
                + snapshot["reserved_tokens"]
                + snapshot["remaining_tokens"]
            ) == 16000

            assert snapshot["reserved_tokens"] == (
                snapshot["active_token_reservations"] * 10
            )

    run_concurrently(execute)

    snapshot = budget.snapshot()

    assert snapshot["total_tokens"] == 800
    assert snapshot["reserved_tokens"] == 0
    assert snapshot["remaining_tokens"] == 15200
    assert not snapshot["terminated"]


def test_concurrent_first_termination_reason():
    budget = RuntimeBudget(
        RuntimeLimits(
            max_tool_calls=0,
            max_llm_calls=0,
        )
    )

    def execute(index):
        try:
            if index % 2 == 0:
                budget.consume_tool_call()
            else:
                budget.consume_llm_call()

        except RuntimeLimitExceeded as error:
            return error.code

        raise AssertionError("Runtime limit bypassed")

    results = run_concurrently(execute)

    assert len(set(results)) == 1

    reason = budget.termination_reason

    assert reason["code"] == results[0]

    assert reason["code"] in {
        "tool_call_limit_exceeded",
        "llm_call_limit_exceeded",
    }

    assert budget.terminated


def test_concurrent_accounting_after_termination():
    budget = RuntimeBudget(
        RuntimeLimits(
            max_tool_calls=0,
            max_total_tokens=16000,
        )
    )

    reservations = [
        budget.reserve_tokens(500)
        for _ in range(16)
    ]

    with pytest.raises(ToolCallLimitExceeded):
        budget.consume_tool_call()

    def settle(index):
        with pytest.raises(ToolCallLimitExceeded):
            budget.settle_tokens(
                reservations[index],
                300,
            )

    run_concurrently(settle)

    snapshot = budget.snapshot()

    assert snapshot["total_tokens"] == 4800
    assert snapshot["reserved_tokens"] == 0
    assert snapshot["remaining_tokens"] == 11200
    assert snapshot["active_token_reservations"] == 0

    assert snapshot["termination_reason"] == (
        ToolCallLimitExceeded().to_dict()
    )


def test_concurrent_workflow_isolation():
    budgets = [
        RuntimeBudget(
            RuntimeLimits(max_total_tokens=1000)
        )
        for _ in range(16)
    ]

    def execute(index):
        budget = budgets[index]

        budget.consume_agent_step()

        reservation = budget.reserve_tokens(400)
        budget.settle_tokens(reservation, 200)

        return budget.snapshot()

    snapshots = run_concurrently(execute)

    for snapshot in snapshots:
        assert snapshot["agent_steps"] == 1
        assert snapshot["total_tokens"] == 200
        assert snapshot["reserved_tokens"] == 0
        assert snapshot["remaining_tokens"] == 800
        assert not snapshot["terminated"]
