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

ContextGap = Literal["meteorological_context", "temporal_context"]
EvidenceGap = Literal[
    ContextGap, "independent_measurement", "validated_initial_evidence",
]
GapStatus = Literal["open", "resolved", "unavailable"]
SourceName = Literal["weather", "pm25_history"]
StopReason = Literal[
    "investigation_not_required",
    "invalid_initial_evidence",
    "evidence_sufficient",
    "round_limit_reached",
    "evidence_limit_reached",
    "no_additional_source",
]


class AttemptOutcome(TypedDict):
    status: Literal["accepted", "empty", "rejected", "conflicting", "unavailable", "skipped"]
    reason: Literal[
        "evidence_admitted",
        "no_local_records",
        "invalid_local_records",
        "no_eligible_evidence",
        "no_new_eligible_evidence",
        "conflicting_observations",
        "cache_read_failed",
        "cache_scan_limit",
        "collection_disabled",
    ]


class CollectionAttempt(AttemptOutcome):
    source: SourceName


class EvidenceRecord(TypedDict):
    """Normalized evidence, used for both candidates and admitted records."""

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
    investigation_attempts: list[CollectionAttempt]
    investigation_attempted_sources: list[SourceName]
    investigation_gap_assessments: dict[EvidenceGap, GapStatus]
    investigation_gaps: list[EvidenceGap]
    investigation_stop_reason: StopReason | None


def create_investigation_state() -> InvestigationState:
    """Create isolated state for a new investigation."""

    return {
        "investigation_status": "pending",
        "investigation_round": 0,
        "investigation_evidence": [],
        "investigation_attempts": [],
        "investigation_attempted_sources": [],
        "investigation_gap_assessments": {},
        "investigation_gaps": [],
        "investigation_stop_reason": None,
    }
