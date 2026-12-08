"""Trusted registry of permitted CITYMIND tools."""

from dataclasses import dataclass
from collections.abc import Callable
from types import MappingProxyType

from citymind.tools.result_validation import (
    validate_city_information_result,
    validate_measurement_quality_result,
    validate_pm25_result,
)


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    required_arguments: tuple[str, ...]
    read_only: bool
    validate_result: Callable[[dict, dict], dict]


def _measurement_result(validator):
    def validate(result, arguments):
        measurement = {
            "value": arguments["value"],
            "period": {"datetimeTo": {"utc": arguments["measured_at"]}},
        }
        return validator(result, measurement)

    return validate


TOOL_REGISTRY = MappingProxyType({
    "get_city_information": ToolSpec(
        name="get_city_information",
        description="Read static city capabilities.",
        required_arguments=("city_id",),
        read_only=True,
        validate_result=lambda result, arguments: validate_city_information_result(
            result, arguments["city_id"]
        ),
    ),
    "analyze_pm25": ToolSpec(
        name="analyze_pm25",
        description="Analyze PM2.5 severity and freshness.",
        required_arguments=("value", "measured_at"),
        read_only=True,
        validate_result=_measurement_result(validate_pm25_result),
    ),
    "check_measurement_quality": ToolSpec(
        name="check_measurement_quality",
        description="Check measurement freshness.",
        required_arguments=("value", "measured_at"),
        read_only=True,
        validate_result=_measurement_result(validate_measurement_quality_result),
    ),
})


def read_only_tools() -> tuple[str, ...]:
    return tuple(name for name, spec in sorted(TOOL_REGISTRY.items()) if spec.read_only)


def advisory_tools(*, city_id: str | None = None) -> tuple[str, ...]:
    """Discover read-only tools whose arguments the caller can bind."""
    return tuple(
        name for name in read_only_tools()
        if city_id is not None or "city_id" not in TOOL_REGISTRY[name].required_arguments
    )


def get_tool_spec(name: str) -> ToolSpec:
    if type(name) is not str or name not in TOOL_REGISTRY:
        raise ValueError("Tool is not permitted")

    return TOOL_REGISTRY[name]
