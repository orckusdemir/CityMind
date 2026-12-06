"""Conservative offline provider quality diagnostics.

Numeric quality and accepted-record ratios describe
returned input only. They do not establish source
completeness, freshness or operational authorization.
"""

from dataclasses import dataclass
from enum import Enum

from citymind.ingestion.provider_interface import (
    ProviderId,
)

from citymind.ingestion.provider_capability import (
    get_provider_capability,
)

from citymind.ingestion.provider_result import (
    ProviderQualitySummary,
    QualityStatus,
    QualityUnit,
)


class QualityIssue(str, Enum):

    EMPTY_INPUT = "empty_input"
    NO_VALID_DATA = "no_valid_data"
    MISSING_DATA = "missing_data"
    INVALID_DATA = "invalid_data"
    QUARANTINED_DATA = "quarantined_data"
    REJECTED_RECORDS = "rejected_records"
    DUPLICATE_RECORDS = "duplicate_records"
    CONFLICTING_RECORDS = "conflicting_records"
    POSSIBLE_TRUNCATION = "possible_truncation"


def _ratio(
    numerator: int,
    denominator: int,
) -> float | None:

    if denominator == 0:
        return None

    return round(
        numerator / denominator,
        6,
    )


def _validate_quality(
    quality: ProviderQualitySummary,
) -> ProviderQualitySummary:

    if type(quality) is not ProviderQualitySummary:
        raise TypeError("Invalid provider quality")

    return ProviderQualitySummary(
        unit=quality.unit,
        total=quality.total,
        valid=quality.valid,
        missing=quality.missing,
        invalid=quality.invalid,
        quarantined=quality.quarantined,
        rejected=quality.rejected,
        duplicates=quality.duplicates,
        conflicts=quality.conflicts,
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class ProviderQualityAssessment:

    provider_id: ProviderId
    quality: ProviderQualitySummary
    possible_truncation: bool = False

    def __post_init__(self) -> None:

        if type(self.provider_id) is not ProviderId:
            raise TypeError("Invalid provider identity")

        if type(self.possible_truncation) is not bool:
            raise TypeError("Invalid truncation flag")

        capability = get_provider_capability(
            self.provider_id
        )

        quality = _validate_quality(self.quality)

        if quality.unit is not capability.quality_unit:
            raise ValueError(
                "Provider quality unit mismatch"
            )

        if (
            self.possible_truncation
            and self.provider_id is not ProviderId.BARCELONA
        ):
            raise ValueError(
                "Unexpected truncation flag"
            )

        if (
            self.possible_truncation
            and quality.total == 0
        ):
            raise ValueError(
                "Empty input cannot be truncated"
            )

        object.__setattr__(
            self,
            "quality",
            quality,
        )

    @property
    def unit(self) -> QualityUnit:
        return self.quality.unit

    @property
    def numeric_status(self) -> QualityStatus:
        return self.quality.status

    @property
    def valid_input_ratio(self) -> float | None:

        return self.quality.valid_ratio

    @property
    def accepted_ratio(self) -> float | None:

        return _ratio(
            self.quality.accepted,
            self.quality.total,
        )

    @property
    def valid_accepted_ratio(self) -> float | None:

        return _ratio(
            self.quality.valid,
            self.quality.accepted,
        )

    @property
    def missing_ratio(self) -> float | None:

        return _ratio(
            self.quality.missing,
            self.quality.total,
        )

    @property
    def invalid_ratio(self) -> float | None:

        return _ratio(
            self.quality.invalid,
            self.quality.total,
        )

    @property
    def quarantined_ratio(self) -> float | None:

        return _ratio(
            self.quality.quarantined,
            self.quality.total,
        )

    @property
    def excluded_count(self) -> int:

        return (
            self.quality.rejected
            + self.quality.duplicates
            + self.quality.conflicts
        )

    @property
    def excluded_ratio(self) -> float | None:

        return _ratio(
            self.excluded_count,
            self.quality.total,
        )

    @property
    def issues(self) -> tuple[QualityIssue, ...]:

        issues = []

        if self.quality.total == 0:
            issues.append(QualityIssue.EMPTY_INPUT)

        elif self.quality.valid == 0:
            issues.append(QualityIssue.NO_VALID_DATA)

        for count, issue in (
            (
                self.quality.missing,
                QualityIssue.MISSING_DATA,
            ),
            (
                self.quality.invalid,
                QualityIssue.INVALID_DATA,
            ),
            (
                self.quality.quarantined,
                QualityIssue.QUARANTINED_DATA,
            ),
            (
                self.quality.rejected,
                QualityIssue.REJECTED_RECORDS,
            ),
            (
                self.quality.duplicates,
                QualityIssue.DUPLICATE_RECORDS,
            ),
            (
                self.quality.conflicts,
                QualityIssue.CONFLICTING_RECORDS,
            ),
        ):

            if count:
                issues.append(issue)

        if self.possible_truncation:
            issues.append(
                QualityIssue.POSSIBLE_TRUNCATION
            )

        return tuple(issues)

    @property
    def has_quality_issues(self) -> bool:

        return bool(self.issues)

    @property
    def dataset_completeness_verified(self) -> bool:

        return False

    @property
    def temporal_quality_verified(self) -> bool:

        return False

    @property
    def operational_use_authorized(self) -> bool:

        return False

    @property
    def live_alert_allowed(self) -> bool:

        return False


def assess_provider_quality(
    *,
    provider_id: ProviderId,
    quality: ProviderQualitySummary,
    possible_truncation: bool = False,
) -> ProviderQualityAssessment:

    return ProviderQualityAssessment(
        provider_id=provider_id,
        quality=quality,
        possible_truncation=possible_truncation,
    )
