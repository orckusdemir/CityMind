"""Conservative freshness and alert eligibility assessment."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

from citymind.ingestion.provider_calendar import provider_local_date

from citymind.ingestion.observation_schema import (
    NormalizedAirQualityObservation,
)


MAX_DATA_AGE_HOURS = 24


FreshnessStatus = Literal[
    "unknown",
    "fresh",
    "stale",
    "future",
    "unusable",
]


@dataclass(frozen=True, slots=True)
class FreshnessAssessment:

    status: FreshnessStatus

    age_seconds: float | None

    eligible_for_historical_analysis: bool

    eligible_for_live_alert: Literal[False]

    reason: str


def assess_observation_freshness(
    observation: NormalizedAirQualityObservation,
    *,
    now: datetime,
) -> FreshnessAssessment:

    if type(observation) is not NormalizedAirQualityObservation:
        raise TypeError("Expected normalized observation")

    if (
        type(now) is not datetime
        or now.tzinfo is None
        or now.utcoffset() is None
    ):
        raise ValueError(
            "Assessment time must be timezone-aware"
        )

    now = now.astimezone(timezone.utc)

    if observation.retrieved_at > now:
        return FreshnessAssessment(
            status="future",
            age_seconds=None,
            eligible_for_historical_analysis=False,
            eligible_for_live_alert=False,
            reason="future_retrieval_timestamp",
        )

    if observation.quality_status != "valid":
        return FreshnessAssessment(
            status="unusable",
            age_seconds=None,
            eligible_for_historical_analysis=False,
            eligible_for_live_alert=False,
            reason="nonvalid_measurement",
        )

    if observation.measured_at is None:

        calendar_date = now.date()

        if observation.provider_id == "izmir_municipality":
            calendar_date = provider_local_date(
                observation.provider_id,
                now,
            )

        if observation.observation_date > calendar_date:
            return FreshnessAssessment(
                status="future",
                age_seconds=None,
                eligible_for_historical_analysis=False,
                eligible_for_live_alert=False,
                reason="future_observation_date",
            )

        return FreshnessAssessment(
            status="unknown",
            age_seconds=None,
            eligible_for_historical_analysis=(
                observation.observation_date < calendar_date
            ),
            eligible_for_live_alert=False,
            reason="exact_measurement_time_unverified",
        )

    age_seconds = (
        now - observation.measured_at
    ).total_seconds()

    if age_seconds < 0:
        return FreshnessAssessment(
            status="future",
            age_seconds=age_seconds,
            eligible_for_historical_analysis=False,
            eligible_for_live_alert=False,
            reason="future_measurement_timestamp",
        )

    if age_seconds > MAX_DATA_AGE_HOURS * 3600:
        return FreshnessAssessment(
            status="stale",
            age_seconds=age_seconds,
            eligible_for_historical_analysis=True,
            eligible_for_live_alert=False,
            reason="measurement_age_exceeded",
        )

    return FreshnessAssessment(
        status="fresh",
        age_seconds=age_seconds,
        eligible_for_historical_analysis=True,
        eligible_for_live_alert=False,
        reason="live_alert_policy_disabled",
    )
