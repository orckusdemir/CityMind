"""Internal state for bounded investigations."""

from typing import Literal, TypedDict


InvestigationStatus = Literal[
    "pending",
    "collecting",
    "sufficient",
    "insufficient",
    "not_required",
    "terminated",
]


class EvidenceRecord(TypedDict):
    """A validated additional evidence record."""

    evidence_id: str
    source: str
    kind: str
    observed_at: str
    payload: dict


class InvestigationState(TypedDict):
    """Internal investigation lifecycle state."""

    investigation_status: InvestigationStatus
    investigation_round: int
    investigation_evidence: list[EvidenceRecord]
    investigation_attempted_sources: list[str]
    investigation_gaps: list[str]
    investigation_stop_reason: str | None


def create_investigation_state() -> InvestigationState:
    """Create isolated state for a new investigation."""

    return {
        "investigation_status": "pending",
        "investigation_round": 0,
        "investigation_evidence": [],
        "investigation_attempted_sources": [],
        "investigation_gaps": [],
        "investigation_stop_reason": None,
    }
