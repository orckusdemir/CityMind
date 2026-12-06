"""Trusted registry of permitted CITYMIND tools."""

from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    required_arguments: tuple[str, ...]
    read_only: bool


TOOL_REGISTRY = MappingProxyType({
    "get_city_information": ToolSpec(
        name="get_city_information",
        description="Read static city capabilities.",
        required_arguments=("city_id",),
        read_only=True,
    ),
    "analyze_pm25": ToolSpec(
        name="analyze_pm25",
        description="Analyze PM2.5 severity and freshness.",
        required_arguments=("value", "measured_at"),
        read_only=True,
    ),
    "check_measurement_quality": ToolSpec(
        name="check_measurement_quality",
        description="Check measurement freshness.",
        required_arguments=("value", "measured_at"),
        read_only=True,
    ),
})


def get_tool_spec(name: str) -> ToolSpec:
    if type(name) is not str or name not in TOOL_REGISTRY:
        raise ValueError("Tool is not permitted")

    return TOOL_REGISTRY[name]
