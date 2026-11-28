import asyncio
from unittest.mock import patch

from citymind.llm.schemas import ToolSelectionOutput
from citymind.tools.executor import execute_selected_tool_safely


def test_no_tool_skips_execution():
    selection = ToolSelectionOutput(
        tool_name="no_tool",
        reason="Existing evidence is sufficient",
    )

    with patch(
        "citymind.tools.executor.call_citymind_mcp_tool"
    ) as tool:
        result = asyncio.run(
            execute_selected_tool_safely(selection, {})
        )
        tool.assert_not_called()

    assert result == {
        "tool_status": "skipped",
        "tool_result": None,
    }


def test_unauthorized_tool_cannot_execute():
    selection = ToolSelectionOutput.model_construct(
        tool_name="send_alert",
        reason="Unauthorized action",
    )

    with patch(
        "citymind.tools.executor.call_citymind_mcp_tool"
    ) as tool:
        result = asyncio.run(
            execute_selected_tool_safely(selection, {})
        )
        tool.assert_not_called()

    assert result == {
        "tool_status": "unavailable",
        "tool_result": None,
    }


def test_invalid_tool_result_is_rejected():
    selection = ToolSelectionOutput(
        tool_name="analyze_pm25",
        reason="Verify severity",
    )
    state = {
        "measurement": {
            "value": 42.0,
            "period": {"datetimeTo": {"utc": "2022-01-01T12:00:00Z"}},
        }
    }

    with patch(
        "citymind.tools.executor.call_citymind_mcp_tool",
        return_value={"eligible_for_live_alert": True},
    ) as tool:
        result = asyncio.run(
            execute_selected_tool_safely(selection, state)
        )
        tool.assert_awaited_once()

    assert result["tool_status"] == "unavailable"
    assert result["tool_result"] is None


def test_tool_timeout_safe_fallback():
    selection = ToolSelectionOutput(
        tool_name="analyze_pm25",
        reason="Verify severity",
    )
    state = {
        "measurement": {
            "value": 42.0,
            "period": {"datetimeTo": {"utc": "2022-01-01T12:00:00Z"}},
        }
    }

    async def slow_tool(*args, **kwargs):
        await asyncio.sleep(10)

    with patch(
        "citymind.tools.executor.TOOL_TIMEOUT_SECONDS", 0.1
    ), patch(
        "citymind.tools.executor.call_citymind_mcp_tool",
        side_effect=slow_tool,
    ) as tool:
        result = asyncio.run(
            execute_selected_tool_safely(selection, state)
        )
        tool.assert_awaited_once()

    assert result["tool_status"] == "unavailable"
    assert result["tool_result"] is None


def test_tool_investigation_preserves_decision():
    from unittest.mock import Mock
    from citymind.agents.graph import build_citymind_graph

    measurement = {
        "value": 42.0,
        "period": {"datetimeTo": {"utc": "2022-01-01T12:00:00Z"}},
    }

    baseline = build_citymind_graph().invoke(
        {"measurement": measurement}
    )

    provider = Mock()
    provider.generate.return_value = (
        '{"tool_name":"no_tool","reason":"Evidence sufficient"}'
    )

    with patch(
        "citymind.agents.llm_fallback.run_safe_llm_investigation",
        return_value={"llm_status": "unavailable", "llm_investigation": None},
    ):
        graph = build_citymind_graph(
            llm_provider=provider,
            embedding_provider=object(),
            enable_tools=True,
        )
        result = asyncio.run(
            graph.ainvoke({"measurement": measurement})
        )

    assert result["tool_status"] == "skipped"
    assert result["decision"] == baseline["decision"]
    assert result["report"] == baseline["report"]
    assert result["report"]["live_alert_created"] is False
    provider.generate.assert_called_once()
