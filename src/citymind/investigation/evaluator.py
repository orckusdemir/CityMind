"""Deterministic assessment of investigation needs."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from citymind.agents.evidence import (
    build_investigation_evidence,
)
from citymind.investigation.planner import EVIDENCE_SOURCES
from citymind.investigation.state import EvidenceGap, EvidenceRecord, GapStatus


@dataclass(frozen=True, slots=True)
class EvidenceAssessment:
    status: Literal[
        "not_required",
        "insufficient",
        "sufficient",
    ]

    gaps: tuple[EvidenceGap, ...]
    reason: str


def evaluate_initial_evidence(
    state: dict,
) -> EvidenceAssessment:
    """Validate initial evidence and identify gaps."""

    try:
        evidence = build_investigation_evidence(state)
    except (ValueError, TypeError, KeyError):
        return EvidenceAssessment(
            status="insufficient",
            gaps=("validated_initial_evidence",),
            reason="Initial evidence could not be validated",
        )

    if not evidence["is_fresh"]:
        return EvidenceAssessment(
            status="not_required",
            gaps=(),
            reason="Historical measurement",
        )

    if (
        not evidence["eligible_for_live_alert"]
        and evidence["severity"] != "review"
    ):
        return EvidenceAssessment(
            status="not_required",
            gaps=(),
            reason="No additional investigation required",
        )

    return EvidenceAssessment(
        status="insufficient",
        gaps=(
            "independent_measurement",
            "meteorological_context",
            "temporal_context",
        ),
        reason="Additional environmental evidence required",
    )


def assess_gaps(
    required_gaps: Iterable[EvidenceGap],
    admitted: list[EvidenceRecord],
) -> dict[EvidenceGap, GapStatus]:
    """Assess each required gap against admitted evidence and current capabilities."""

    assessments: dict[EvidenceGap, GapStatus] = {
        gap: "open" for gap in required_gaps
    }

    if "independent_measurement" in assessments:
        # This capability requires an explicit physical-authority contract.
        assessments["independent_measurement"] = "unavailable"

    for source in EVIDENCE_SOURCES.values():
        if assessments.get(source.gap) == "open" and any(source.matches(item) for item in admitted):
            assessments[source.gap] = "resolved"

    return assessments
