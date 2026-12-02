"""Security tests for CITYMIND runtime limits."""

import pytest

from citymind.runtime import (
    RuntimeConfigurationError,
    RuntimeLimits,
    load_runtime_limits,
    validate_runtime_limits,
)


@pytest.mark.parametrize(
    "field,value",
    [
        ("max_agent_steps", 0),
        ("max_agent_steps", -1),
        ("max_agent_steps", 101),
        ("max_agent_steps", True),
        ("max_agent_steps", 1.5),
        ("max_agent_steps", "10"),
        ("max_agent_steps", None),

        ("max_tool_calls", -1),
        ("max_tool_calls", 51),
        ("max_tool_calls", False),

        ("max_llm_calls", -1),
        ("max_llm_calls", 21),
        ("max_llm_calls", True),

        ("max_retries", -1),
        ("max_retries", 6),
        ("max_retries", False),

        ("max_total_tokens", 0),
        ("max_total_tokens", 100001),
        ("max_total_tokens", True),

        ("max_consecutive_failures", 0),
        ("max_consecutive_failures", 11),
        ("max_consecutive_failures", True),

        ("max_runtime_seconds", 0),
        ("max_runtime_seconds", -1),
        ("max_runtime_seconds", 301),
        ("max_runtime_seconds", float("nan")),
        ("max_runtime_seconds", float("inf")),
        ("max_runtime_seconds", float("-inf")),
        ("max_runtime_seconds", True),
        ("max_runtime_seconds", "60"),
        ("max_runtime_seconds", None),
        ("max_runtime_seconds", 10**1000),

        ("tool_timeout_seconds", 0),
        ("tool_timeout_seconds", -1),
        ("tool_timeout_seconds", 61),
        ("tool_timeout_seconds", float("nan")),
        ("tool_timeout_seconds", float("inf")),
        ("tool_timeout_seconds", True),
        ("tool_timeout_seconds", "10"),
        ("tool_timeout_seconds", 0.0001),
    ],
)
def test_invalid_runtime_values_are_rejected(
    field, value
):
    with pytest.raises(RuntimeConfigurationError):
        RuntimeLimits(**{field: value})


@pytest.mark.parametrize(
    "value",
    [
        None,
        {},
        [],
        "invalid",
        True,
        123,
    ],
)
def test_invalid_configuration_objects(value):
    with pytest.raises(RuntimeConfigurationError):
        validate_runtime_limits(value)


def test_tool_timeout_cannot_exceed_global_runtime():
    with pytest.raises(RuntimeConfigurationError):
        RuntimeLimits(
            max_runtime_seconds=5.0,
            tool_timeout_seconds=10.0,
        )


@pytest.mark.parametrize(
    "variable,value",
    [
        ("CITYMIND_MAX_AGENT_STEPS", ""),
        ("CITYMIND_MAX_AGENT_STEPS", "abc"),
        ("CITYMIND_MAX_AGENT_STEPS", "true"),
        ("CITYMIND_MAX_AGENT_STEPS", "1.5"),
        ("CITYMIND_MAX_AGENT_STEPS", "-1"),
        ("CITYMIND_MAX_AGENT_STEPS", "999999"),
        ("CITYMIND_MAX_TOOL_CALLS", "-1"),
        ("CITYMIND_MAX_LLM_CALLS", "999"),
        ("CITYMIND_MAX_RETRIES", "-1"),
        ("CITYMIND_MAX_TOTAL_TOKENS", "0"),
        ("CITYMIND_MAX_CONSECUTIVE_FAILURES", "0"),
        ("CITYMIND_MAX_RUNTIME_SECONDS", "nan"),
        ("CITYMIND_MAX_RUNTIME_SECONDS", "inf"),
        ("CITYMIND_MAX_RUNTIME_SECONDS", "-inf"),
        ("CITYMIND_MAX_RUNTIME_SECONDS", "1e999"),
        ("CITYMIND_TOOL_TIMEOUT_SECONDS", "nan"),
        ("CITYMIND_TOOL_TIMEOUT_SECONDS", "0"),
    ],
)
def test_invalid_environment_values_are_rejected(
    monkeypatch, variable, value
):
    with pytest.raises(RuntimeConfigurationError):
        monkeypatch.setenv(variable, value)
        load_runtime_limits()


def test_invalid_environment_value_is_not_exposed(
    monkeypatch,
):
    sensitive_value = "CITYMIND_TEST_SECRET_MARKER"

    monkeypatch.setenv(
        "CITYMIND_MAX_AGENT_STEPS",
        sensitive_value,
    )

    with pytest.raises(
        RuntimeConfigurationError
    ) as exc:
        load_runtime_limits()

    assert sensitive_value not in str(exc.value)
    assert exc.value.__suppress_context__ is True


def test_invalid_environment_timeout_combination(
    monkeypatch,
):
    monkeypatch.setenv(
        "CITYMIND_MAX_RUNTIME_SECONDS", "5"
    )
    monkeypatch.setenv(
        "CITYMIND_TOOL_TIMEOUT_SECONDS", "10"
    )

    with pytest.raises(RuntimeConfigurationError):
        load_runtime_limits()
