"""Graph-compatible bounded investigation controller."""

from copy import deepcopy

from citymind.agents.evidence import (
    build_investigation_evidence,
)
from citymind.investigation.config import InvestigationLimits
from citymind.investigation.state import (
    create_investigation_state,
)
from citymind.investigation.evaluator import (
    evaluate_initial_evidence,
)
from citymind.investigation.planner import plan_next_source
from citymind.investigation.collector import collect_evidence
from citymind.investigation.normalizer import parse_utc
from citymind.runtime.context import get_active_budget


def finalize_state(result, limits):
    """Determine whether further investigation is possible."""

    if result["investigation_stop_reason"] is not None:
        return result

    if not result["investigation_gaps"]:
        result["investigation_status"] = "sufficient"
        reason = "evidence_sufficient"

    elif result["investigation_round"] >= limits.max_rounds:
        reason = "round_limit_reached"

    elif (
        len(result["investigation_evidence"])
        >= limits.max_evidence_records
    ):
        reason = "evidence_limit_reached"

    elif plan_next_source(result, limits) is None:
        reason = "no_additional_source"

    else:
        return result

    result["investigation_stop_reason"] = reason
    return result


def initialize_investigation(
    state,
    *,
    limits=None,
):
    """Initialize a new isolated investigation."""

    limits = limits or InvestigationLimits()
    result = create_investigation_state()

    assessment = evaluate_initial_evidence(state)

    result["investigation_status"] = assessment.status
    result["investigation_gaps"] = list(assessment.gaps)

    if assessment.status == "not_required":
        result["investigation_stop_reason"] = (
            "investigation_not_required"
        )

    elif "validated_initial_evidence" in assessment.gaps:
        result["investigation_stop_reason"] = (
            "invalid_initial_evidence"
        )

    return finalize_state(result, limits)


def investigation_step(
    state,
    *,
    limits=None,
    raw_directory="data/raw",
):
    """Execute at most one evidence collection round."""

    limits = limits or InvestigationLimits()
    budget = get_active_budget()

    if budget is not None:
        budget.ensure_active()

    result = {
        key: deepcopy(state[key])
        for key in create_investigation_state()
    }

    result = finalize_state(result, limits)

    if result["investigation_stop_reason"] is not None:
        return result

    source = plan_next_source(result, limits)

    if source is None:
        return finalize_state(result, limits)

    initial = build_investigation_evidence(state)
    reference_time = parse_utc(initial["measured_at"])

    result["investigation_round"] += 1

    result["investigation_attempted_sources"].append(
        source.name
    )

    remaining = (
        limits.max_evidence_records
        - len(result["investigation_evidence"])
    )

    try:
        evidence = collect_evidence(
            source.name,
            reference_time,
            raw_directory=raw_directory,
            max_records=min(
                remaining,
                1 if source.name == "weather" else 3,
            ),
        )

    except (OSError, ValueError):
        evidence = []

    existing = {
        item["evidence_id"]
        for item in result["investigation_evidence"]
    }

    added = 0

    for item in evidence:
        if item["evidence_id"] in existing:
            continue

        if (
            len(result["investigation_evidence"])
            >= limits.max_evidence_records
        ):
            break

        result["investigation_evidence"].append(item)
        existing.add(item["evidence_id"])
        added += 1

    if added:
        result["investigation_gaps"].remove(source.gap)

    result["investigation_status"] = (
        "insufficient"
        if result["investigation_gaps"]
        else "sufficient"
    )

    if budget is not None:
        budget.ensure_active()

    return finalize_state(result, limits)


def route_investigation(state):
    """Continue only while additional research is permitted."""

    if state["investigation_stop_reason"] is not None:
        return "finish"

    return "collect"


def run_bounded_investigation(
    state,
    *,
    limits=None,
    raw_directory="data/raw",
):
    """Standalone entry point using the same bounded steps."""

    limits = limits or InvestigationLimits()

    result = initialize_investigation(
        state,
        limits=limits,
    )

    for _ in range(limits.max_rounds):
        if route_investigation(result) == "finish":
            break

        result = investigation_step(
            {**state, **result},
            limits=limits,
            raw_directory=raw_directory,
        )

    return finalize_state(result, limits)
