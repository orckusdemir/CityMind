"""Deterministic identity for normalized observations."""

import hashlib
import json

from citymind.ingestion.observation_schema import (
    NormalizedAirQualityObservation,
)

IDENTITY_VERSION = 1

def observation_identity(
    observation: NormalizedAirQualityObservation,
) -> str:
    """Identify a logical observation independently of retrieval."""

    if type(observation) is not NormalizedAirQualityObservation:
        raise TypeError(
            "Expected normalized observation"
        )

    if observation.measured_at is not None:
        temporal_identity = [
            "timestamp",
            observation.measured_at.isoformat(),
        ]

    elif observation.averaging_period == "daily":
        temporal_identity = [
            "date",
            observation.observation_date.isoformat(),
        ]

    else:
        raise ValueError(
            "Insufficient temporal identity"
        )

    identity = [
        IDENTITY_VERSION,
        observation.city_id,
        observation.country_code,
        observation.provider_id,
        observation.source_type,
        observation.region_id,
        observation.station_id,
        observation.pollutant,
        observation.averaging_period,
        temporal_identity,
    ]

    encoded = json.dumps(
        identity,
        ensure_ascii=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")

    digest = hashlib.sha256(encoded).hexdigest()

    return f"obs-v{IDENTITY_VERSION}-{digest}"
