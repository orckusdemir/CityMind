"""Versioned air quality observation data contract."""

from datetime import date, datetime, timezone
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class NormalizedAirQualityObservation(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
        allow_inf_nan=False,
    )

    schema_version: Literal[1] = 1

    city_id: Literal[
        "izmir",
        "vienna",
        "barcelona",
    ]

    country_code: Literal["TR", "AT", "ES"]

    provider_id: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[a-z0-9_]+$",
    )

    source_type: Literal[
        "physical_measurement",
        "model_estimate",
    ]

    region_id: str = Field(
        min_length=1,
        max_length=128,
    )

    region_name: str = Field(
        min_length=1,
        max_length=200,
    )

    station_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=128,
    )

    pollutant: Literal[
        "pm25",
        "pm10",
        "no2",
        "no",
        "nox",
        "o3",
        "so2",
        "co",
        "dust",
    ]

    value: float | None = Field(
        default=None,
        ge=0,
    )

    unit: Literal["µg/m³"] = "µg/m³"

    observation_date: date

    measured_at: datetime | None = None

    retrieved_at: datetime

    averaging_period: Literal[
        "30min",
        "1h",
        "8h",
        "24h",
        "daily",
        "instantaneous",
        "unknown",
    ]

    quality_status: Literal[
        "valid",
        "missing",
        "invalid",
        "quarantined",
    ]

    source_url: str = Field(
        min_length=1,
        max_length=2048,
        pattern=r"^https://",
    )

    eligible_for_live_alert: Literal[False] = False

    @field_validator("measured_at", "retrieved_at")
    @classmethod
    def validate_timestamp(cls, value):

        if value is None:
            return None

        if (
            value.tzinfo is None
            or value.utcoffset() is None
        ):
            raise ValueError(
                "Timestamp must be timezone-aware"
            )

        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def validate_consistency(self):

        expected_country = {
            "izmir": "TR",
            "vienna": "AT",
            "barcelona": "ES",
        }

        if self.country_code != expected_country[self.city_id]:
            raise ValueError(
                "City and country mismatch"
            )

        if self.quality_status == "valid":
            if self.value is None:
                raise ValueError(
                    "Valid observation requires a value"
                )

        elif self.value is not None:
            raise ValueError(
                "Non-valid observation cannot expose a value"
            )

        if (
            self.measured_at is not None
            and self.measured_at > self.retrieved_at
        ):
            raise ValueError(
                "Measurement timestamp exceeds retrieval time"
            )

        return self
