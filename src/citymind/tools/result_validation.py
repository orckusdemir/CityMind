"""Validate untrusted MCP tool results."""

from citymind.detection.anomaly import detect_pm25_anomaly
from citymind.mcp.errors import MCPInvalidResponseError


def validate_pm25_result(result: dict, measurement: dict) -> dict:
    """Verify PM2.5 results against deterministic analysis."""

    expected = detect_pm25_anomaly(measurement)

    if type(result) is not dict:
        raise MCPInvalidResponseError("Invalid PM2.5 result")

    if set(result) != set(expected):
        raise MCPInvalidResponseError("Unexpected PM2.5 result fields")

    for key, value in expected.items():
        if type(result[key]) is not type(value) or result[key] != value:
            raise MCPInvalidResponseError("Inconsistent PM2.5 result")

    return expected


def validate_measurement_quality_result(
    result: dict,
    measurement: dict,
) -> dict:
    """Verify MCP measurement quality results."""

    from citymind.tools.measurement_quality import measurement_quality_tool

    expected = measurement_quality_tool(measurement)

    if type(result) is not dict:
        raise MCPInvalidResponseError("Invalid quality result")

    if set(result) != set(expected):
        raise MCPInvalidResponseError("Unexpected quality result fields")

    for key, value in expected.items():
        if type(result[key]) is not type(value):
            raise MCPInvalidResponseError("Invalid quality result type")

        if key == "age_hours":
            if not abs(result[key] - value) <= 0.02:
                raise MCPInvalidResponseError("Inconsistent measurement age")
        elif result[key] != value:
            raise MCPInvalidResponseError("Inconsistent quality result")

    return expected


def validate_city_information_result(
    result: dict,
    city_id: str,
) -> dict:
    """Verify MCP city information deterministically."""

    from citymind.tools.city_information import (
        get_city_information,
    )

    expected = get_city_information(city_id)

    if type(result) is not dict:
        raise MCPInvalidResponseError("Invalid city information")

    if set(result) != set(expected):
        raise MCPInvalidResponseError("Unexpected city fields")

    for key, value in expected.items():
        received = result[key]

        if type(received) is not type(value):
            raise MCPInvalidResponseError("Invalid city field type")

        if type(value) is list:
            if any(type(item) is not str for item in received):
                raise MCPInvalidResponseError("Invalid pollutant type")

        if received != value:
            raise MCPInvalidResponseError("Inconsistent city information")

    return expected
