"""Deterministic assessment of investigation needs."""

from dataclasses import dataclass
from typing import Literal

from citymind.agents.evidence import (
    build_investigation_evidence,
)


@dataclass(frozen=True, slots=True)
class EvidenceAssessment:
    status: Literal[
        "not_required",
        "insufficient",
        "sufficient",
    ]

    gaps: tuple[str, ...]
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
