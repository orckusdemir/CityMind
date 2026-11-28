from unittest.mock import patch

import pytest

from citymind.agents.graph import build_citymind_graph


@pytest.mark.parametrize(
    "measurement",
    [{}, {"value": -10}, {"value": True}],
)
def test_invalid_input_never_reaches_llm(measurement):
    graph = build_citymind_graph(
        llm_provider=object(),
        embedding_provider=object(),
    )

    with patch(
        "citymind.agents.llm_fallback.run_llm_investigation"
    ) as investigation:
        result = graph.invoke({"measurement": measurement})

        assert result["coordination_status"] == "rejected"
        assert "llm_investigation" not in result
        investigation.assert_not_called()


@pytest.mark.parametrize("status", ["completed", "unavailable"])
def test_llm_preserves_deterministic_decision(status):
    measurement = {
        "value": 42.0,
        "period": {
            "datetimeTo": {"utc": "2022-01-01T12:00:00Z"}
        },
    }

    baseline = build_citymind_graph().invoke(
        {"measurement": measurement}
    )

    investigation = {"summary": "Historical measurement"}

    with patch(
        "citymind.agents.llm_fallback.run_safe_llm_investigation",
        return_value={
            "llm_status": status,
            "llm_investigation": (
                investigation if status == "completed" else None
            ),
        },
    ) as mocked:
        graph = build_citymind_graph(
            llm_provider=object(),
            embedding_provider=object(),
        )
        result = graph.invoke({"measurement": measurement})

    mocked.assert_called_once()
    assert result["llm_status"] == status
    assert result["decision"] == baseline["decision"]
    assert result["report"] == baseline["report"]
    assert result["report"]["live_alert_created"] is False
