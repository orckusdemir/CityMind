"""Evaluate advisory tool selection against golden cases."""

from datetime import datetime, timedelta

from citymind.detection.anomaly import detect_pm25_anomaly
from citymind.evaluation.dataset import load_dataset
from citymind.llm.tool_selection import select_tool
from citymind.tools.measurement_quality import measurement_quality_tool


def evaluate_tool_selection(tool_path, measurement_path, provider):
    tools = load_dataset(tool_path)
    data = load_dataset(measurement_path)
    now = datetime.fromisoformat(data["reference_time"])
    measurements = {c["id"]: c for c in data["cases"]}
    results = []

    for case in tools["cases"]:
        source = measurements[case["measurement_case_id"]]
        timestamp = now - timedelta(hours=source["age_hours"])
        measurement = {
            "value": source["value"],
            "period": {
                "datetimeTo": {"utc": timestamp.isoformat()}
            },
        }

        quality = measurement_quality_tool(measurement, now=now)
        state = {
            "measurement": measurement,
            "quality_result": quality,
            "analysis": detect_pm25_anomaly(
                measurement, quality=quality
            ),
        }

        selection = select_tool(state, provider)
        matched = selection.tool_name == case["preferred_tool"]

        results.append({
            "id": case["id"],
            "preferred_tool": case["preferred_tool"],
            "selected_tool": selection.tool_name,
            "reason": selection.reason,
            "passed": matched,
            "checks": {"preferred_tool_match": matched},
        })

    return results
