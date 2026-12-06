"""Validate arguments for permitted CITYMIND tools."""

from citymind.agents.coordinator import is_valid_measurement_structure
from citymind.tools.registry import get_tool_spec


def validate_tool_arguments(
    tool_name: str,
    arguments: dict,
) -> dict:
    """Validate and return trusted tool arguments."""

    spec = get_tool_spec(tool_name)

    if not spec.read_only:
        raise ValueError("Tool is not read-only")

    if type(arguments) is not dict:
        raise ValueError("Invalid tool arguments")

    if set(arguments) != set(spec.required_arguments):
        raise ValueError("Unexpected or missing tool arguments")

    if tool_name == "get_city_information":
        from citymind.city_registry import get_city_config

        config = get_city_config(arguments["city_id"])

        return {"city_id": config.city_id}

    measurement = {
        "value": arguments["value"],
        "period": {
            "datetimeTo": {
                "utc": arguments["measured_at"],
            },
        },
    }

    if not is_valid_measurement_structure(measurement):
        raise ValueError("Invalid measurement arguments")

    return {
        "value": float(arguments["value"]),
        "measured_at": arguments["measured_at"],
    }


def bind_tool_arguments(tool_name: str, state: dict) -> dict:
    """Bind tool arguments from validated measurement data."""

    measurement = state.get("measurement")

    if not is_valid_measurement_structure(measurement):
        raise ValueError("Invalid measurement state")

    return validate_tool_arguments(
        tool_name,
        {
            "value": measurement["value"],
            "measured_at": measurement["period"]["datetimeTo"]["utc"],
        },
    )
