"""Integrated offline processing for Izmir air quality data."""

from dataclasses import dataclass
from datetime import date, datetime

from citymind.ingestion.izmir_municipality import (
    validate_payload_envelope,
)

from citymind.ingestion.izmir_batch import (
    BatchResult,
    normalize_batch,
)

from citymind.ingestion.izmir_quality import (
    DataQualityReport,
    build_quality_report,
)

from citymind.ingestion.observation_schema import (
    NormalizedAirQualityObservation,
)

from citymind.ingestion.observation_freshness import (
    FreshnessAssessment,
    assess_observation_freshness,
)

from citymind.ingestion.observation_identity import (
    observation_identity,
)


@dataclass(frozen=True, slots=True)
class AssessedObservation:

    observation_id: str

    observation: NormalizedAirQualityObservation

    freshness: FreshnessAssessment


@dataclass(frozen=True, slots=True)
class IngestionResult:

    batch: BatchResult

    quality: DataQualityReport

    assessed_observations: tuple[
        AssessedObservation, ...
    ]

    @property
    def historical_candidates(
        self,
    ) -> tuple[NormalizedAirQualityObservation, ...]:

        return tuple(
            item.observation
            for item in self.assessed_observations
            if item.freshness.eligible_for_historical_analysis
        )

    @property
    def live_alert_candidates(
        self,
    ) -> tuple[NormalizedAirQualityObservation, ...]:

        return ()


def process_izmir_payload(
    payload: object,
    *,
    requested_date: date,
    retrieved_at: datetime,
    now: datetime,
) -> IngestionResult:
    """Process a bounded payload without external side effects."""

    if (
        type(now) is not datetime
        or now.tzinfo is None
        or now.utcoffset() is None
    ):
        raise ValueError(
            "Assessment time must be timezone-aware"
        )

    records = validate_payload_envelope(payload)

    batch = normalize_batch(
        records,
        requested_date=requested_date,
        retrieved_at=retrieved_at,
    )

    if retrieved_at > now:
        raise ValueError(
            "Retrieval timestamp exceeds assessment time"
        )

    quality = build_quality_report(batch)

    assessed = tuple(
        AssessedObservation(
            observation_id=observation_identity(
                observation
            ),
            observation=observation,
            freshness=assess_observation_freshness(
                observation,
                now=now,
            ),
        )
        for observation in batch.observations
    )

    return IngestionResult(
        batch=batch,
        quality=quality,
        assessed_observations=assessed,
    )


from datetime import timezone

from citymind.ingestion.izmir_municipality import (
    fetch_observation_batch,
)


def ingest_izmir_observations(
    requested_date: date,
) -> IngestionResult:
    """Explicit, on-demand ingestion without persistence."""

    payload = fetch_observation_batch(
        requested_date
    )

    retrieved_at = datetime.now(timezone.utc)

    return process_izmir_payload(
        payload,
        requested_date=requested_date,
        retrieved_at=retrieved_at,
        now=retrieved_at,
    )
