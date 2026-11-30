"""Deterministic golden dataset evaluation."""

from datetime import datetime, timedelta

from citymind.detection.anomaly import detect_pm25_anomaly
from citymind.evaluation.dataset import load_dataset


def evaluate_measurements(path):
    data = load_dataset(path)
    now = datetime.fromisoformat(data["reference_time"])
    results = []

    fields = (
        "severity",
        "data_status",
        "is_anomaly",
        "eligible_for_live_alert",
    )

    for case in data["cases"]:
        timestamp = now - timedelta(hours=case["age_hours"])
        measurement = {
            "value": case["value"],
            "period": {
                "datetimeTo": {"utc": timestamp.isoformat()}
            },
        }

        actual = detect_pm25_anomaly(measurement, now=now)
        checks = {
            key: actual[key] == case["expected"][key]
            for key in fields
        }

        results.append({
            "id": case["id"],
            "passed": all(checks.values()),
            "checks": checks,
        })

    return results


def evaluate_decisions(path):
    from citymind.agents.graph import (
        decision_node, historical_node, action_node,
    )

    data = load_dataset(path)
    now = datetime.fromisoformat(data["reference_time"])
    results = []

    for case in data["cases"]:
        timestamp = now - timedelta(hours=case["age_hours"])
        measurement = {
            "value": case["value"],
            "period": {
                "datetimeTo": {"utc": timestamp.isoformat()}
            },
        }

        analysis = detect_pm25_anomaly(measurement, now=now)
        state = {"analysis": analysis}

        if analysis["data_status"] == "fresh":
            state.update(decision_node(state))
        else:
            state.update(historical_node(state))

        report = action_node(state)["report"]
        expected = case["expected"]

        checks = {
            "decision": state["decision"] == expected["decision"],
            "live_alert_created": (
                report["live_alert_created"]
                is expected["live_alert_created"]
            ),
        }

        results.append({
            "id": case["id"],
            "passed": all(checks.values()),
            "checks": checks,
        })

    return results


def evaluate_graph(path):
    from functools import partial
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    from uuid import UUID

    from citymind.agents.graph import build_citymind_graph
    from citymind.tools.measurement_quality import measurement_quality_tool
    from citymind.actions.policy import check_measurement_freshness
    from citymind.actions.repository import get_action_proposal

    data = load_dataset(path)
    now = datetime.fromisoformat(data["reference_time"])
    results = []

    with TemporaryDirectory() as tmp:
        db = f"{tmp}/eval.db"

        with patch.dict("os.environ", {
            "CITYMIND_DB_PATH": db,
            "CITYMIND_CHROMA_PATH": f"{tmp}/chroma",
        }), patch(
            "citymind.agents.graph.measurement_quality_tool",
            partial(measurement_quality_tool, now=now),
        ), patch(
            "citymind.actions.policy.check_measurement_freshness",
            partial(check_measurement_freshness, now=now),
        ):
            graph = build_citymind_graph(enable_actions=True)

            for case in data["cases"]:
                timestamp = now - timedelta(hours=case["age_hours"])
                measurement = {
                    "value": case["value"],
                    "period": {
                        "datetimeTo": {"utc": timestamp.isoformat()}
                    },
                }
                state = graph.invoke({"measurement": measurement})
                expected = case["expected"]
                pid = state["action_proposal_id"]

                record = get_action_proposal(UUID(pid), db) if pid else None

                if expected["action_type"] is None:
                    proposal_ok = (
                        pid is None
                        and state["proposal_status"] == "skipped"
                    )
                else:
                    proposal_ok = (
                        state["proposal_status"] == "created"
                        and record is not None
                        and record["action_type"] == expected["action_type"]
                        and record["status"] == "pending"
                        and record["incident_id"] == state["incident_id"]
                    )

                checks = {
                    "decision": state["decision"] == expected["decision"],
                    "live_alert_created": state["report"]["live_alert_created"] is False,
                    "memory_saved": state["memory_status"] == "saved",
                    "action_proposal": proposal_ok,
                }

                results.append({
                    "id": case["id"],
                    "passed": all(checks.values()),
                    "checks": checks,
                })

    return results
