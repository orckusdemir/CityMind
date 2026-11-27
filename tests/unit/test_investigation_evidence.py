"""Critical evidence validation tests."""

import pytest

from citymind.agents.evidence import build_investigation_evidence
from citymind.agents.graph import investigation_node


@pytest.fixture
def state():
    data = {
        "measurement": {
            "value": 42.0,
            "period": {
                "datetimeTo": {
                    "utc": "2022-01-01T12:00:00Z"
                }
            },
        }
    }
    data.update(investigation_node(data))
    return data


def test_historical_evidence(state):
    state["private_metadata"] = "must_not_be_exported"
    evidence = build_investigation_evidence(state)

    assert len(evidence) == 10
    assert evidence["value"] == 42.0
    assert evidence["severity"] == "high"
    assert evidence["data_status"] == "stale"
    assert evidence["eligible_for_live_alert"] is False
    assert "private_metadata" not in evidence


@pytest.mark.parametrize(
    "section,field,value",
    [
        ("analysis", "value", 99.0),
        ("analysis", "severity", "normal"),
        ("analysis", "eligible_for_live_alert", True),
        ("quality_result", "age_hours", 12.0),
        ("quality_result", "age_hours", float("nan")),
        ("quality_result", "measured_at", "2023-01-01T12:00:00Z"),
    ],
)
def test_reject_inconsistent_evidence(
    state, section, field, value
):
    state[section][field] = value

    with pytest.raises(ValueError):
        build_investigation_evidence(state)
