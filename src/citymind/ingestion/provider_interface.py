"""Common offline provider contract for CityMind.

This module defines provider identity, source classification
and an offline processing interface.

It does not authorize network access, persistence, redistribution
or live alerts.
"""

from dataclasses import dataclass
from citymind.ingestion.provider_calendar import provider_local_date

from datetime import date, datetime, timezone
from enum import Enum
from typing import Protocol, TypeVar


class ProviderId(str, Enum):
    """Supported municipal provider identities."""

    IZMIR = "izmir_municipality"
    VIENNA = "vienna_municipality"
    BARCELONA = "catalonia_xvpca"


class SourceType(str, Enum):
    """Distinguish observations from model-derived data."""

    PHYSICAL_MEASUREMENT = "physical_measurement"
    MODEL_ESTIMATE = "model_estimate"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class ProviderRequest:
    """Explicit context for offline payload processing."""

    provider_id: ProviderId
    retrieved_at: datetime
    now: datetime
    requested_date: date | None = None

    def __post_init__(self) -> None:

        if type(self.provider_id) is not ProviderId:
            raise TypeError("Invalid provider identity")

        for field_name in ("retrieved_at", "now"):

            value = getattr(self, field_name)

            if (
                type(value) is not datetime
                or value.tzinfo is None
                or value.utcoffset() is None
            ):
                raise ValueError(
                    f"{field_name} must be timezone-aware"
                )

            object.__setattr__(
                self,
                field_name,
                value.astimezone(timezone.utc),
            )

        if self.retrieved_at > self.now:
            raise ValueError(
                "Retrieval timestamp exceeds assessment time"
            )

        if self.requested_date is not None:

            if type(self.requested_date) is not date:
                raise TypeError("Invalid requested date")

            if self.requested_date > provider_local_date(
                self.provider_id.value,
                self.now,
            ):
                raise ValueError(
                    "Requested date cannot be in the future"
                )


ResultT = TypeVar("ResultT", covariant=True)


class ProviderAdapter(Protocol[ResultT]):
    """Structural contract for offline provider adapters."""

    @property
    def provider_id(self) -> ProviderId:
        ...

    @property
    def source_type(self) -> SourceType:
        ...

    def process_payload(
        self,
        payload: object,
        *,
        request: ProviderRequest,
    ) -> ResultT:
        """Process supplied data without external side effects."""
        ...
