"""Validated persistent investigation record contracts."""

from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
)

from citymind.investigation.state import EvidenceRecord


class EvidenceSnapshot(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        allow_inf_nan=False,
    )

    evidence_id: str = Field(
        min_length=1,
        max_length=128,
    )

    source: str = Field(
        min_length=1,
        max_length=128,
    )

    kind: str = Field(
        min_length=1,
        max_length=128,
    )

    observed_at: AwareDatetime

    temperature_c: float | None = Field(
        default=None, ge=-100, le=70
    )

    humidity_percent: float | None = Field(
        default=None, ge=0, le=100
    )

    wind_speed_kmh: float | None = Field(
        default=None, ge=0, le=500
    )

    pm25_value: float | None = Field(
        default=None, ge=0, le=10000
    )


class InvestigationRecord(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        allow_inf_nan=False,
    )

    schema_version: Literal[1] = 1

    investigation_id: UUID = Field(
        default_factory=uuid4,
    )

    recorded_at: AwareDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    measurement_origin: Literal[
        "trusted_local_cache",
        "user_supplied",
        "synthetic",
    ]

    measurement_value: float = Field(
        ge=0,
        strict=True,
    )

    measured_at: AwareDatetime

    status: Literal[
        "sufficient",
        "insufficient",
        "not_required",
        "terminated",
    ]

    rounds: int = Field(
        ge=0,
        le=100,
        strict=True,
    )

    decision: str = Field(
        min_length=1,
        max_length=128,
    )

    severity: Literal[
        "normal",
        "review",
        "high",
    ]

    data_status: Literal[
        "fresh",
        "stale",
    ]

    stop_reason: str | None = Field(
        default=None,
        max_length=512,
    )

    attempted_sources: tuple[str, ...] = Field(
        default_factory=tuple,
        max_length=50,
    )

    remaining_gaps: tuple[str, ...] = Field(
        default_factory=tuple,
        max_length=50,
    )

    evidence: tuple[EvidenceSnapshot, ...] = Field(
        default_factory=tuple,
        max_length=100,
    )

    incident_id: int | None = Field(
        default=None,
        ge=1,
        le=2**63 - 1,
    )

    llm_enabled: Literal[False] = False
    live_alert_created: Literal[False] = False


def snapshot_evidence(item: EvidenceRecord) -> EvidenceSnapshot:
    """Project admitted evidence into the existing history format."""
    payload = item["payload"]
    fields = {}

    if item["source"] == "Open-Meteo" and item["kind"] == "modeled_weather":
        fields = {
            "temperature_c": payload["temperature_c"],
            "humidity_percent": payload["humidity_percent"],
            "wind_speed_kmh": payload["wind_speed_kmh"],
        }
    elif item["source"] == "OpenAQ" and item["kind"] == "historical_measurements":
        fields = {"pm25_value": payload["value"]}

    return EvidenceSnapshot(
        evidence_id=item["evidence_id"],
        source=item["source"],
        kind=item["kind"],
        observed_at=item["observed_at"],
        **fields,
    )
