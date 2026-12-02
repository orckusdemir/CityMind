"""Deterministic planning for bounded investigations."""

from dataclasses import dataclass
from types import MappingProxyType

from citymind.investigation.config import InvestigationLimits


@dataclass(frozen=True, slots=True)
class EvidenceSource:
    name: str
    kind: str
    gap: str


EVIDENCE_SOURCES = MappingProxyType({
    "weather": EvidenceSource(
        name="weather",
        kind="modeled_weather",
        gap="meteorological_context",
    ),
    "pm25_history": EvidenceSource(
        name="pm25_history",
        kind="historical_measurements",
        gap="temporal_context",
    ),
})


def plan_next_source(
    state: dict,
    limits: InvestigationLimits,
) -> EvidenceSource | None:
    """Select an unattempted, permitted evidence source."""

    if state["investigation_round"] >= limits.max_rounds:
        return None

    if (
        len(state["investigation_evidence"])
        >= limits.max_evidence_records
    ):
        return None

    if state["investigation_status"] != "insufficient":
        return None

    attempted = set(
        state["investigation_attempted_sources"]
    )

    gaps = set(state["investigation_gaps"])

    for source in EVIDENCE_SOURCES.values():
        if source.name in attempted:
            continue

        if source.gap in gaps:
            return source

    return None
