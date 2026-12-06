"""
CITYMIND MCP Client Bridge.

Calls tools through the CityMind MCP server
using the standard MCP protocol.
"""

import json
import os
import sys

from citymind.tools.validation import validate_tool_arguments
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from citymind.mcp.errors import (
    MCPConnectionError,
    MCPInvalidResponseError,
    MCPToolExecutionError,
)


async def call_citymind_mcp_tool(
    tool_name: str,
    arguments: dict,
) -> dict:
    """
    Start the local MCP server, call a tool,
    and return its result as a dictionary.

    Does not send live alerts.
    """

    arguments = validate_tool_arguments(tool_name, arguments)

    allowed_env = (
        "PATH",
        "HOME",
        "LANG",
        "LC_ALL",
        "TMPDIR",
        "SYSTEMROOT",
        "TEMP",
        "TMP",
    )

    env = {
        key: os.environ[key]
        for key in allowed_env
        if key in os.environ
    }

    env["PYTHONPATH"] = os.path.abspath("src")

    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "citymind.mcp.server"],
        env=env,
    )

    try:
        async with stdio_client(server_params) as (
            read,
            write,
        ):
            return await _call_tool_with_session(
                read, write, tool_name, arguments
            )
    except ConnectionError as exc:
        raise MCPConnectionError(
            "MCP connection failed"
        ) from exc


async def _call_tool_with_session(
    read, write, tool_name, arguments
):
    async with ClientSession(read, write) as session:
        await session.initialize()

        result = await session.call_tool(
            tool_name,
            arguments=arguments,
        )

        if result.isError:
            raise MCPToolExecutionError(
                f"MCP tool failed: {tool_name}"
            )

        if result.structuredContent is not None:
            data = result.structuredContent
        else:
            if not result.content:
                raise MCPInvalidResponseError(
                    "MCP tool returned no content"
                )

            if result.content[0].type != "text":
                raise MCPInvalidResponseError(
                    "Unexpected MCP response type"
                )

            try:
                data = json.loads(
                    result.content[0].text
                )
            except (json.JSONDecodeError, TypeError) as exc:
                raise MCPInvalidResponseError(
                    "Invalid MCP JSON response"
                ) from exc

        if not isinstance(data, dict):
            raise MCPInvalidResponseError(
                "MCP tool must return a dictionary"
            )

        if tool_name == "get_city_information":
            from citymind.tools.result_validation import (
                validate_city_information_result,
            )

            return validate_city_information_result(
                data,
                arguments["city_id"],
            )

        return data
