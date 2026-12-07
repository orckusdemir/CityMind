"""Safe reporting for incomplete environmental investigations."""

from copy import deepcopy

from citymind.investigation.evaluator import assess_gaps, evaluate_initial_evidence


def investigation_stop_node(state):
    """Report unresolved evidence gaps without taking action."""

    analysis = state["analysis"]

    return {
        "decision": "insufficient_evidence",
        "report": {
            "pollutant": analysis["pollutant"],
            "value": analysis["value"],
            "unit": analysis["unit"],
            "severity": analysis["severity"],
            "data_status": analysis["data_status"],
            "decision": "insufficient_evidence",
            "live_alert_created": False,
            "message": (
                "Additional evidence is required. "
                "No autonomous action was authorized."
            ),
            "investigation": {
                "status": state["investigation_status"],
                "rounds": state["investigation_round"],
                "stop_reason": state[
                    "investigation_stop_reason"
                ],
                "attempted_sources": deepcopy(
                    state["investigation_attempted_sources"]
                ),
                "remaining_gaps": deepcopy(
                    state["investigation_gaps"]
                ),
                "evidence": deepcopy(
                    state["investigation_evidence"]
                ),
            },
        },
    }


def route_investigation_outcome(state):
    """Prevent unresolved investigations from authorizing actions."""

    if not isinstance(state, dict) or "investigation_gap_assessments" not in state:
        return "safe_stop"

    outcome = (
        state["investigation_status"], state["investigation_stop_reason"],
    )

    assessments = state["investigation_gap_assessments"]
    if state["investigation_gaps"]:
        return "safe_stop"
    if assessments:
        if outcome != ("sufficient", "evidence_sufficient") or any(
            status != "resolved" for status in assessments.values()
        ):
            return "safe_stop"
    elif outcome != ("not_required", "investigation_not_required"):
        return "safe_stop"

    required = evaluate_initial_evidence(state).gaps
    if set(assessments) != set(required):
        return "safe_stop"
    if required and assess_gaps(required, state["investigation_evidence"]) != assessments:
        return "safe_stop"

    if state["quality_result"]["data_status"] != "fresh":
        return "historical"

    return "current"
