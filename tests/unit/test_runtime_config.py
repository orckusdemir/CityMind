"""Unit tests for CITYMIND runtime configuration."""

from dataclasses import FrozenInstanceError

import pytest

from citymind.runtime import (
    RuntimeConfigurationError,
    RuntimeLimits,
    load_runtime_limits,
    validate_runtime_limits,
)


ENV_DEFAULTS = {
    "CITYMIND_MAX_AGENT_STEPS": "10",
    "CITYMIND_MAX_TOOL_CALLS": "15",
    "CITYMIND_MAX_LLM_CALLS": "5",
    "CITYMIND_MAX_RUNTIME_SECONDS": "60",
    "CITYMIND_TOOL_TIMEOUT_SECONDS": "10",
    "CITYMIND_MAX_RETRIES": "2",
    "CITYMIND_MAX_TOTAL_TOKENS": "16000",
    "CITYMIND_MAX_CONSECUTIVE_FAILURES": "3",
}


@pytest.fixture(autouse=True)
def clean_runtime_environment(monkeypatch):
    """Prevent external configuration from affecting tests."""
    for name in ENV_DEFAULTS:
        monkeypatch.delenv(name, raising=False)


def test_default_runtime_limits():
    limits = RuntimeLimits()

    assert limits.max_agent_steps == 10
    assert limits.max_tool_calls == 15
    assert limits.max_llm_calls == 5
    assert limits.max_runtime_seconds == 60.0
    assert limits.tool_timeout_seconds == 10.0
    assert limits.max_retries == 2
    assert limits.max_total_tokens == 16000
    assert limits.max_consecutive_failures == 3


def test_default_environment_configuration():
    assert load_runtime_limits() == RuntimeLimits()


def test_runtime_limits_are_immutable():
    limits = RuntimeLimits()

    with pytest.raises(FrozenInstanceError):
        limits.max_agent_steps = 100


def test_validate_runtime_limits():
    validate_runtime_limits(RuntimeLimits())


def test_zero_optional_call_limits():
    limits = RuntimeLimits(
        max_tool_calls=0,
        max_llm_calls=0,
        max_retries=0,
    )

    assert limits.max_tool_calls == 0
    assert limits.max_llm_calls == 0
    assert limits.max_retries == 0


def test_minimum_runtime_limits():
    limits = RuntimeLimits(
        max_agent_steps=1,
        max_tool_calls=0,
        max_llm_calls=0,
        max_runtime_seconds=1.0,
        tool_timeout_seconds=0.001,
        max_retries=0,
        max_total_tokens=1,
        max_consecutive_failures=1,
    )

    validate_runtime_limits(limits)


def test_maximum_runtime_limits():
    limits = RuntimeLimits(
        max_agent_steps=100,
        max_tool_calls=50,
        max_llm_calls=20,
        max_runtime_seconds=300.0,
        tool_timeout_seconds=60.0,
        max_retries=5,
        max_total_tokens=100000,
        max_consecutive_failures=10,
    )

    validate_runtime_limits(limits)


@pytest.mark.parametrize(
    "variable,attribute,value,expected",
    [
        (
            "CITYMIND_MAX_AGENT_STEPS",
            "max_agent_steps", "20", 20,
        ),
        (
            "CITYMIND_MAX_TOOL_CALLS",
            "max_tool_calls", "25", 25,
        ),
        (
            "CITYMIND_MAX_LLM_CALLS",
            "max_llm_calls", "8", 8,
        ),
        (
            "CITYMIND_MAX_RUNTIME_SECONDS",
            "max_runtime_seconds", "90.5", 90.5,
        ),
        (
            "CITYMIND_TOOL_TIMEOUT_SECONDS",
            "tool_timeout_seconds", "15.5", 15.5,
        ),
        (
            "CITYMIND_MAX_RETRIES",
            "max_retries", "3", 3,
        ),
        (
            "CITYMIND_MAX_TOTAL_TOKENS",
            "max_total_tokens", "32000", 32000,
        ),
        (
            "CITYMIND_MAX_CONSECUTIVE_FAILURES",
            "max_consecutive_failures", "5", 5,
        ),
    ],
)
def test_environment_overrides(
    monkeypatch, variable, attribute, value, expected
):
    monkeypatch.setenv(variable, value)

    limits = load_runtime_limits()

    assert getattr(limits, attribute) == expected


def test_configuration_instances_are_independent(
    monkeypatch,
):
    first = load_runtime_limits()

    monkeypatch.setenv(
        "CITYMIND_MAX_AGENT_STEPS", "25"
    )

    second = load_runtime_limits()

    assert first.max_agent_steps == 10
    assert second.max_agent_steps == 25
    assert first is not second


def test_tool_timeout_equal_to_global_runtime():
    limits = RuntimeLimits(
        max_runtime_seconds=10.0,
        tool_timeout_seconds=10.0,
    )

    validate_runtime_limits(limits)
