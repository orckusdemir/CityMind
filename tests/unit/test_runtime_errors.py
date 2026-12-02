"""Tests for CITYMIND runtime security exceptions."""

import json

import pytest

from citymind.runtime import (
    RuntimeConfigurationError,
    RuntimeLimitExceeded,
    AgentStepLimitExceeded,
    ToolCallLimitExceeded,
    LLMCallLimitExceeded,
    RuntimeDeadlineExceeded,
    TokenBudgetExceeded,
    RetryLimitExceeded,
    ConsecutiveFailureLimitExceeded,
)


ERROR_CASES = [
    (
        RuntimeLimitExceeded,
        "runtime_limit_exceeded",
        "Runtime resource limit exceeded.",
    ),
    (
        AgentStepLimitExceeded,
        "agent_step_limit_exceeded",
        "Agent step limit exceeded.",
    ),
    (
        ToolCallLimitExceeded,
        "tool_call_limit_exceeded",
        "Tool call limit exceeded.",
    ),
    (
        LLMCallLimitExceeded,
        "llm_call_limit_exceeded",
        "LLM call limit exceeded.",
    ),
    (
        RuntimeDeadlineExceeded,
        "runtime_deadline_exceeded",
        "Workflow runtime deadline exceeded.",
    ),
    (
        TokenBudgetExceeded,
        "token_budget_exceeded",
        "Token budget exceeded.",
    ),
    (
        RetryLimitExceeded,
        "retry_limit_exceeded",
        "Retry limit exceeded.",
    ),
    (
        ConsecutiveFailureLimitExceeded,
        "consecutive_failure_limit_exceeded",
        "Consecutive failure limit exceeded.",
    ),
]


@pytest.mark.parametrize(
    "error_type,code,message",
    ERROR_CASES,
)
def test_runtime_error_hierarchy(
    error_type, code, message
):
    error = error_type()

    assert isinstance(error, RuntimeLimitExceeded)
    assert isinstance(error, RuntimeError)


@pytest.mark.parametrize(
    "error_type,code,message",
    ERROR_CASES,
)
def test_runtime_error_code(
    error_type, code, message
):
    assert error_type().code == code


@pytest.mark.parametrize(
    "error_type,code,message",
    ERROR_CASES,
)
def test_runtime_error_message(
    error_type, code, message
):
    assert str(error_type()) == message


@pytest.mark.parametrize(
    "error_type,code,message",
    ERROR_CASES,
)
def test_structured_runtime_error(
    error_type, code, message
):
    assert error_type().to_dict() == {
        "code": code,
        "message": message,
    }


@pytest.mark.parametrize(
    "error_type,code,message",
    ERROR_CASES,
)
def test_runtime_error_is_json_serializable(
    error_type, code, message
):
    payload = error_type().to_dict()

    assert json.loads(json.dumps(payload)) == payload


@pytest.mark.parametrize(
    "error_type,code,message",
    ERROR_CASES,
)
def test_runtime_error_rejects_custom_message(
    error_type, code, message
):
    with pytest.raises(TypeError):
        error_type("untrusted external content")


@pytest.mark.parametrize(
    "error_type,code,message",
    ERROR_CASES,
)
def test_runtime_error_caught_by_base_class(
    error_type, code, message
):
    with pytest.raises(RuntimeLimitExceeded):
        raise error_type()


@pytest.mark.parametrize(
    "error_type,code,message",
    ERROR_CASES,
)
def test_structured_error_is_independent(
    error_type, code, message
):
    error = error_type()

    payload = error.to_dict()
    payload["code"] = "modified"
    payload["message"] = "modified"

    assert error.to_dict() == {
        "code": code,
        "message": message,
    }


def test_runtime_error_codes_are_unique():
    codes = [
        error_type().code
        for error_type, _, _ in ERROR_CASES
    ]

    assert len(codes) == len(set(codes))


def test_configuration_error_is_separate():
    assert not issubclass(
        RuntimeConfigurationError,
        RuntimeLimitExceeded,
    )


def test_ordinary_runtime_error_is_not_limit_error():
    assert not isinstance(
        RuntimeError("ordinary failure"),
        RuntimeLimitExceeded,
    )
