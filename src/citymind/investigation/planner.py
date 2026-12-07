"""Deterministic planning for bounded investigations."""

from dataclasses import dataclass
from types import MappingProxyType

from citymind.investigation.config import InvestigationLimits
from citymind.investigation.state import (
    ContextGap,
    EvidenceRecord,
    InvestigationState,
    SourceName,
)


@dataclass(frozen=True, slots=True)
class EvidenceSource:
    name: SourceName
    provider: str
    kind: str
    gap: ContextGap
    max_records: int

    def matches(self, evidence: EvidenceRecord) -> bool:
        return evidence["source"] == self.provider and evidence["kind"] == self.kind


EVIDENCE_SOURCES = MappingProxyType({
    "weather": EvidenceSource(
        name="weather",
        provider="Open-Meteo",
        kind="modeled_weather",
        gap="meteorological_context",
        max_records=1,
    ),
    "pm25_history": EvidenceSource(
        name="pm25_history",
        provider="OpenAQ",
        kind="historical_measurements",
        gap="temporal_context",
        max_records=3,
    ),
})


def plan_next_source(
    state: InvestigationState,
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

    attempted = {attempt["source"] for attempt in state["investigation_attempts"]}
    assessments = state["investigation_gap_assessments"]

    for source in EVIDENCE_SOURCES.values():
        if source.name in attempted:
            continue

        if assessments.get(source.gap) == "open":
            return source

    return None
