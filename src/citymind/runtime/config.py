"""
CITYMIND Runtime Limit Configuration.

Defines deterministic resource limits for individual
workflow executions.

Runtime limits must not be controlled by LLM outputs
or untrusted workflow inputs.
"""

import math
import os
from dataclasses import dataclass


class RuntimeConfigurationError(ValueError):
    """Raised when runtime configuration is invalid."""


@dataclass(frozen=True, slots=True)
class RuntimeLimits:
    """Immutable runtime resource limits."""

    max_agent_steps: int = 10
    max_tool_calls: int = 15
    max_llm_calls: int = 5

    max_runtime_seconds: float = 60.0
    tool_timeout_seconds: float = 10.0

    max_retries: int = 2
    max_total_tokens: int = 16_000
    max_consecutive_failures: int = 3

    def __post_init__(self) -> None:
        validate_runtime_limits(self)


def _validate_integer(
    name: str,
    value: int,
    minimum: int,
    maximum: int,
) -> None:
    """Validate strict bounded integer configuration."""

    if (
        type(value) is not int
        or not minimum <= value <= maximum
    ):
        raise RuntimeConfigurationError(
            f"Invalid runtime limit: {name}"
        )


def _validate_duration(
    name: str,
    value: float,
    minimum: float,
    maximum: float,
) -> None:
    """Validate finite positive duration configuration."""

    if (
        type(value) not in (int, float)
        or not minimum <= value <= maximum
        or not math.isfinite(value)
    ):
        raise RuntimeConfigurationError(
            f"Invalid runtime duration: {name}"
        )


def validate_runtime_limits(
    limits: RuntimeLimits,
) -> None:
    """Validate runtime limits before workflow execution."""

    if type(limits) is not RuntimeLimits:
        raise RuntimeConfigurationError(
            "Invalid runtime configuration object"
        )

    _validate_integer(
        "max_agent_steps",
        limits.max_agent_steps,
        1,
        100,
    )

    _validate_integer(
        "max_tool_calls",
        limits.max_tool_calls,
        0,
        50,
    )

    _validate_integer(
        "max_llm_calls",
        limits.max_llm_calls,
        0,
        20,
    )

    _validate_integer(
        "max_retries",
        limits.max_retries,
        0,
        5,
    )

    _validate_integer(
        "max_total_tokens",
        limits.max_total_tokens,
        1,
        100_000,
    )

    _validate_integer(
        "max_consecutive_failures",
        limits.max_consecutive_failures,
        1,
        10,
    )

    _validate_duration(
        "max_runtime_seconds",
        limits.max_runtime_seconds,
        1.0,
        300.0,
    )

    _validate_duration(
        "tool_timeout_seconds",
        limits.tool_timeout_seconds,
        0.001,
        60.0,
    )

    if (
        limits.tool_timeout_seconds
        > limits.max_runtime_seconds
    ):
        raise RuntimeConfigurationError(
            "Tool timeout cannot exceed global runtime"
        )


def load_runtime_limits() -> RuntimeLimits:
    """Load validated runtime limits from the environment."""

    try:
        return RuntimeLimits(
            max_agent_steps=int(
                os.getenv(
                    "CITYMIND_MAX_AGENT_STEPS", "10"
                )
            ),
            max_tool_calls=int(
                os.getenv(
                    "CITYMIND_MAX_TOOL_CALLS", "15"
                )
            ),
            max_llm_calls=int(
                os.getenv(
                    "CITYMIND_MAX_LLM_CALLS", "5"
                )
            ),
            max_runtime_seconds=float(
                os.getenv(
                    "CITYMIND_MAX_RUNTIME_SECONDS", "60"
                )
            ),
            tool_timeout_seconds=float(
                os.getenv(
                    "CITYMIND_TOOL_TIMEOUT_SECONDS", "10"
                )
            ),
            max_retries=int(
                os.getenv(
                    "CITYMIND_MAX_RETRIES", "2"
                )
            ),
            max_total_tokens=int(
                os.getenv(
                    "CITYMIND_MAX_TOTAL_TOKENS", "16000"
                )
            ),
            max_consecutive_failures=int(
                os.getenv(
                    "CITYMIND_MAX_CONSECUTIVE_FAILURES", "3"
                )
            ),
        )

    except RuntimeConfigurationError:
        raise

    except (ValueError, OverflowError):
        raise RuntimeConfigurationError(
            "Invalid runtime environment configuration"
        ) from None
