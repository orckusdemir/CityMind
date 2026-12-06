"""Unified offline provider result metadata.

Numeric quality does not imply temporal verification,
license approval or operational eligibility.
"""

from dataclasses import dataclass, field
from enum import Enum

from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
    SourceType,
)


from citymind.ingestion.provider_observation import (
    ProviderObservation,
    ProviderProvenance,
)


class QualityUnit(str, Enum):
    RECORD = "record"
    MEASUREMENT = "measurement"
    HOURLY_MEASUREMENT = "hourly_measurement"


class QualityStatus(str, Enum):
    EMPTY = "empty"
    CLEAN = "clean"
    DEGRADED = "degraded"
    UNUSABLE = "unusable"


def validate_count(name: str, value: int) -> None:

    if type(value) is not int or value < 0:
        raise ValueError(f"Invalid counter: {name}")


@dataclass(frozen=True, slots=True)
class ProviderQualitySummary:

    unit: QualityUnit
    total: int
    valid: int
    missing: int
    invalid: int
    quarantined: int

    rejected: int = 0
    duplicates: int = 0
    conflicts: int = 0

    def __post_init__(self) -> None:

        if type(self.unit) is not QualityUnit:
            raise TypeError("Invalid quality unit")

        for name in (
            "total",
            "valid",
            "missing",
            "invalid",
            "quarantined",
            "rejected",
            "duplicates",
            "conflicts",
        ):
            validate_count(name, getattr(self, name))

        if (
            self.accepted
            + self.rejected
            + self.duplicates
            + self.conflicts
            != self.total
        ):
            raise ValueError("Quality accounting mismatch")

        if self.unit is not QualityUnit.RECORD and (
            self.rejected
            or self.duplicates
            or self.conflicts
        ):
            raise ValueError(
                "Record exclusions require record accounting"
            )

    @property
    def accepted(self) -> int:

        return (
            self.valid
            + self.missing
            + self.invalid
            + self.quarantined
        )

    @property
    def valid_ratio(self) -> float | None:

        if self.total == 0:
            return None

        return round(self.valid / self.total, 6)

    @property
    def status(self) -> QualityStatus:

        if self.total == 0:
            return QualityStatus.EMPTY

        if self.valid == 0:
            return QualityStatus.UNUSABLE

        if self.valid == self.total:
            return QualityStatus.CLEAN

        return QualityStatus.DEGRADED


@dataclass(frozen=True, slots=True)
class ProviderTemporalSummary:

    total: int
    verified: int = 0
    unverified: int = 0
    missing: int = 0
    invalid: int = 0

    def __post_init__(self) -> None:

        for name in (
            "total",
            "verified",
            "unverified",
            "missing",
            "invalid",
        ):
            validate_count(name, getattr(self, name))

        if (
            self.verified
            + self.unverified
            + self.missing
            + self.invalid
            != self.total
        ):
            raise ValueError("Temporal accounting mismatch")


@dataclass(frozen=True, slots=True)
class ProviderRestrictions:
    """Closed permissions for the offline result layer."""

    @property
    def network_authorized(self) -> bool:
        return False

    @property
    def live_alert_allowed(self) -> bool:
        return False

    @property
    def persistence_allowed(self) -> bool:
        return False

    @property
    def redistribution_allowed(self) -> bool:
        return False

    @property
    def historical_use_authorized(self) -> bool:
        return False


@dataclass(frozen=True, slots=True)
class UnifiedProviderResult:
    """Common metadata envelope, not an authorization grant."""

    request: ProviderRequest
    city_id: str
    source_type: SourceType
    quality: ProviderQualitySummary

    temporal: ProviderTemporalSummary | None = None
    possible_truncation: bool = False

    observations: tuple[ProviderObservation, ...] = ()

    restrictions: ProviderRestrictions = field(
        default_factory=ProviderRestrictions,
        init=False,
    )

    @property
    def provider_id(self) -> ProviderId:
        return self.request.provider_id

    @property
    def schema_version(self) -> int:
        return 1

    def __post_init__(self) -> None:

        if type(self.request) is not ProviderRequest:
            raise TypeError("Invalid provider request")

        if type(self.city_id) is not str:
            raise TypeError("Invalid city identity")

        if type(self.source_type) is not SourceType:
            raise TypeError("Invalid source classification")

        if type(self.quality) is not ProviderQualitySummary:
            raise TypeError("Invalid quality summary")

        expected = {
            ProviderId.IZMIR: (
                "izmir",
                QualityUnit.RECORD,
            ),
            ProviderId.VIENNA: (
                "vienna",
                QualityUnit.MEASUREMENT,
            ),
            ProviderId.BARCELONA: (
                "barcelona",
                QualityUnit.HOURLY_MEASUREMENT,
            ),
        }

        expected_city, expected_unit = expected[
            self.provider_id
        ]

        if self.city_id != expected_city:
            raise ValueError("Provider-city mismatch")

        if self.quality.unit is not expected_unit:
            raise ValueError("Provider quality unit mismatch")

        if self.temporal is not None:

            if type(self.temporal) is not ProviderTemporalSummary:
                raise TypeError("Invalid temporal summary")

            if self.temporal.total != self.quality.accepted:
                raise ValueError("Temporal coverage mismatch")

        if self.provider_id in (
            ProviderId.VIENNA,
            ProviderId.BARCELONA,
        ):

            if self.temporal is None:
                raise ValueError("Temporal summary required")

            if self.temporal.verified != 0:
                raise ValueError(
                    "Temporal promotion is not authorized"
                )

        if type(self.observations) is not tuple:
            raise TypeError("Observations must be a tuple")

        if self.observations:

            if self.provider_id is not ProviderId.IZMIR:
                raise ValueError("Observation promotion blocked")

            if self.source_type is not SourceType.PHYSICAL_MEASUREMENT:
                raise ValueError("Observation source classification mismatch")

            if len(self.observations) != self.quality.accepted:
                raise ValueError("Observation coverage mismatch")

            identities = set()

            counts = {
                "valid": 0,
                "missing": 0,
                "invalid": 0,
                "quarantined": 0,
            }

            for item in self.observations:

                if type(item) is not ProviderObservation:
                    raise TypeError("Invalid provider observation")

                if item.request != self.request:
                    raise ValueError("Observation request mismatch")

                identity = item.observation_id

                if identity in identities:
                    raise ValueError("Duplicate observation identity")

                identities.add(identity)

                counts[item.observation.quality_status] += 1

            for name, count in counts.items():

                if count != getattr(self.quality, name):
                    raise ValueError("Observation quality mismatch")

        if type(self.possible_truncation) is not bool:
            raise TypeError("Invalid truncation flag")

        if (
            self.possible_truncation
            and self.provider_id is not ProviderId.BARCELONA
        ):
            raise ValueError("Unexpected truncation flag")


    @property
    def provenance(self) -> ProviderProvenance:

        return ProviderProvenance(request=self.request)

    @property
    def normalized_observations(self) -> tuple:

        return tuple(
            item.observation
            for item in self.observations
        )

    @property
    def historical_candidates(self) -> tuple:
        """Technical candidates, not authorized historical use."""

        return tuple(
            item.observation
            for item in self.observations
            if item.freshness.eligible_for_historical_analysis
        )

    @property
    def live_alert_candidates(self) -> tuple:
        return ()

    @property
    def observation_coverage_complete(self) -> bool:

        return (
            self.provider_id is ProviderId.IZMIR
            and self.source_type is SourceType.PHYSICAL_MEASUREMENT
            and self.request.requested_date is not None
            and len(self.observations) == self.quality.accepted
        )
