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

    requested_date: date | None = None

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

    @field_validator("schema_version", mode="before")
    @classmethod
    def validate_schema_version_type(cls, value):
        if type(value) is not int or value != 1:
            raise ValueError(
                "Invalid schema version"
            )

        return value

    @field_validator(
        "eligible_for_live_alert",
        mode="before",
    )
    @classmethod
    def validate_live_alert_flag(cls, value):
        if value is not False:
            raise ValueError(
                "Live alert flag must be boolean False"
            )

        return value

    @field_validator("value", mode="before")
    @classmethod
    def validate_measurement_type(cls, value):
        if value is not None and type(value) not in (
            int, float
        ):
            raise ValueError(
                "Invalid measurement value type"
            )

        return value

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

        if self.requested_date is not None:
            if self.observation_date > self.requested_date:
                raise ValueError(
                    "Observation date exceeds requested date"
                )

            if self.provider_id == "izmir_municipality":
                expected_url = (
                    "https://openapi.izmir.bel.tr"
                    "/api/ibb/cevre/havadegerleri/"
                    + self.requested_date.isoformat()
                )

                if self.source_url != expected_url:
                    raise ValueError(
                        "Source URL does not match requested date"
                    )

                if (
                    self.city_id != "izmir"
                    or self.country_code != "TR"
                    or self.source_type != "physical_measurement"
                    or self.station_id is not None
                    or self.measured_at is not None
                    or self.averaging_period != "daily"
                    or self.pollutant not in ("pm10", "so2")
                ):
                    raise ValueError(
                        "Incompatible Izmir observation provenance"
                    )

        return self
