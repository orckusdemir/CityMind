"""Graph-compatible bounded investigation controller."""

from copy import deepcopy
from typing import Literal, cast

from citymind.agents.evidence import (
    build_investigation_evidence,
)
from citymind.investigation.config import InvestigationLimits
from citymind.investigation.state import (
    AttemptOutcome,
    EvidenceRecord,
    InvestigationState,
    create_investigation_state,
)
from citymind.investigation.evaluator import (
    assess_gaps,
    evaluate_initial_evidence,
)
from citymind.investigation.planner import EvidenceSource, plan_next_source
from citymind.investigation.collector import collect_evidence
from citymind.investigation.normalizer import parse_utc
from citymind.runtime.context import get_active_budget


def finalize_state(
    result: InvestigationState, limits: InvestigationLimits,
) -> InvestigationState:
    """Determine whether further investigation is possible."""

    if result["investigation_stop_reason"] is not None:
        return result

    if result["investigation_status"] == "not_required":
        result["investigation_stop_reason"] = "investigation_not_required"
        return result

    assessments = assess_gaps(
        result["investigation_gap_assessments"], result["investigation_evidence"],
    )
    result["investigation_gap_assessments"] = assessments
    result["investigation_gaps"] = [
        gap for gap, status in assessments.items() if status != "resolved"
    ]

    result["investigation_status"] = (
        "sufficient" if assessments and not result["investigation_gaps"] else "insufficient"
    )
    if result["investigation_status"] == "sufficient":
        result["investigation_stop_reason"] = "evidence_sufficient"
    elif "validated_initial_evidence" in assessments:
        result["investigation_stop_reason"] = "invalid_initial_evidence"
    elif result["investigation_round"] >= limits.max_rounds:
        result["investigation_stop_reason"] = "round_limit_reached"
    elif (
        len(result["investigation_evidence"])
        >= limits.max_evidence_records
    ):
        result["investigation_stop_reason"] = "evidence_limit_reached"
    elif plan_next_source(result, limits) is None:
        result["investigation_stop_reason"] = "no_additional_source"

    return result


def initialize_investigation(
    state: dict,
    *,
    limits: InvestigationLimits | None = None,
) -> InvestigationState:
    """Initialize a new isolated investigation."""

    limits = limits or InvestigationLimits()
    result = create_investigation_state()

    assessment = evaluate_initial_evidence(state)

    result["investigation_status"] = assessment.status

    result["investigation_gap_assessments"] = {
        gap: "open" for gap in assessment.gaps
    }

    return finalize_state(result, limits)


def admit_candidates(
    source: EvidenceSource,
    candidates: list[EvidenceRecord],
    admitted: list[EvidenceRecord],
    capacity: int,
) -> AttemptOutcome:
    """Admit only new records that match the selected source within capacity."""
    seen = {item["evidence_id"] for item in admitted}
    added = 0
    for item in candidates:
        if added >= capacity:
            break
        if not source.matches(item) or item["evidence_id"] in seen:
            continue
        admitted.append(item)
        seen.add(item["evidence_id"])
        added += 1

    if added:
        return {"status": "accepted", "reason": "evidence_admitted"}
    return {"status": "rejected", "reason": "no_new_eligible_evidence"}


def investigation_step(
    state: dict,
    *,
    limits: InvestigationLimits | None = None,
    raw_directory="data/raw",
) -> InvestigationState:
    """Execute at most one evidence collection round."""

    limits = limits or InvestigationLimits()
    budget = get_active_budget()

    if budget is not None:
        budget.ensure_active()

    result = cast(InvestigationState, {
        key: deepcopy(state[key])
        for key in create_investigation_state()
    })

    if result["investigation_stop_reason"] is not None:
        return result

    source = plan_next_source(result, limits)

    if source is None:
        return finalize_state(result, limits)

    initial = build_investigation_evidence(state)
    reference_time = parse_utc(initial["measured_at"])

    result["investigation_round"] += 1

    admitted = result["investigation_evidence"]
    capacity = min(
        limits.max_evidence_records - len(admitted), source.max_records,
    )

    if raw_directory is None:
        collected: list[EvidenceRecord] | AttemptOutcome = {
            "status": "skipped", "reason": "collection_disabled",
        }
    else:
        collected = collect_evidence(
            source.name,
            reference_time,
            raw_directory=raw_directory,
            max_records=capacity,
        )

    outcome = (
        admit_candidates(source, collected, admitted, capacity)
        if isinstance(collected, list)
        else collected
    )
    attempts = result["investigation_attempts"]
    attempts.append({"source": source.name, **outcome})
    result["investigation_attempted_sources"] = [
        attempt["source"] for attempt in attempts
    ]

    if budget is not None:
        budget.ensure_active()

    return finalize_state(result, limits)


def route_investigation(state: InvestigationState) -> Literal["finish", "collect"]:
    """Continue only while additional research is permitted."""

    if state["investigation_stop_reason"] is not None:
        return "finish"

    return "collect"


def run_bounded_investigation(
    state: dict,
    *,
    limits: InvestigationLimits | None = None,
    raw_directory="data/raw",
) -> InvestigationState:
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
