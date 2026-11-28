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
