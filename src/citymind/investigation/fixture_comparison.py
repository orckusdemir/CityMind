"""Deterministic PM2.5 comparison for registered synthetic fixtures only."""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import StrEnum
from fractions import Fraction
from types import MappingProxyType

from citymind.ingestion.data_quality import MAX_DATA_AGE_HOURS
from citymind.investigation.normalizer import parse_utc, validate_number


FIXTURE_REFERENCE_TIME = datetime(2025, 1, 15, 12, tzinfo=timezone.utc)
# Deliberately small test windows exercise inclusive boundaries. These values
# provide no calibration, exposure guidance, or operational comparability.
FIXTURE_TIME_WINDOW = timedelta(minutes=5)
FIXTURE_AGREEMENT_UG_M3 = 5
FIXTURE_MAX_EVIDENCE_RECORDS = 4
FIXTURE_MAX_PM25 = 10_000  # Reuse the local history normalizer's value range.
_FIXTURE_TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


@dataclass(frozen=True, slots=True)
class FixtureOrigin:
    station: str
    sensor: str
    lineage: str
    location: str


# Source selectors are distinct from origin. The mirror republishes the
# underlying stream and the alternate feed reports from the same sensor.
_FIXTURE_ORIGINS = MappingProxyType({
    "fixture-a": FixtureOrigin("station-a", "sensor-a", "stream-a", "fixture-site"),
    "fixture-a-alternate": FixtureOrigin(
        "station-a", "sensor-a", "stream-a-alternate", "fixture-site",
    ),
    "fixture-a-mirror": FixtureOrigin(
        "station-mirror", "sensor-mirror", "stream-a", "fixture-site",
    ),
    "fixture-b": FixtureOrigin("station-b", "sensor-b", "stream-b", "fixture-site"),
    "fixture-c": FixtureOrigin("station-c", "sensor-c", "stream-c", "fixture-site"),
    "fixture-remote": FixtureOrigin(
        "station-remote", "sensor-remote", "stream-remote", "fixture-other-site",
    ),
})


@dataclass(frozen=True, slots=True)
class FixtureMeasurement:
    source: str
    lineage: str
    evidence_id: str  # Transport metadata. Never used to establish identity.
    location: str
    pollutant: str
    unit: str
    value: int | float
    observed_at: str
    retrieved_at: str


@dataclass(frozen=True, slots=True)
class ValidatedFixture:
    origin: FixtureOrigin
    observed_at: datetime
    value: float

    @property
    def observation(self) -> tuple[str, datetime]:
        return self.origin.lineage, self.observed_at


class FixtureOutcome(StrEnum):
    AGREEMENT = "simulation_agreement"
    DISAGREEMENT = "simulation_disagreement"
    INSUFFICIENT = "insufficient_evidence"
    REJECTED = "rejected_candidate"
    CONFLICT = "conflicting_observations"


class FixtureReason(StrEnum):
    WITHIN_TOLERANCE = "within_fixture_tolerance"
    OUTSIDE_TOLERANCE = "outside_fixture_tolerance"
    NO_CANDIDATE = "missing_independent_candidate"
    CAPACITY = "fixture_capacity_exceeded"
    INVALID_PRIMARY = "invalid_fixture_primary"
    UNKNOWN_SOURCE = "unknown_fixture_source"
    INVALID_LINEAGE = "invalid_fixture_lineage"
    POLLUTANT = "pollutant_mismatch"
    UNIT = "unit_mismatch"
    VALUE = "invalid_value"
    LOCATION = "location_mismatch"
    TIME = "observation_time_mismatch"
    CHRONOLOGY = "invalid_chronology"
    NOT_INDEPENDENT = "shared_sensor_or_lineage"
    DUPLICATE = "duplicate_observation"
    OBSERVATION_CONFLICT = "observation_value_conflict"
    CANDIDATE_CONFLICT = "independent_candidate_conflict"


@dataclass(frozen=True, slots=True)
class FixtureComparison:
    outcome: FixtureOutcome
    reason: FixtureReason


def fixture_observation_time(observed_at: str, retrieved_at: str) -> datetime:
    """Canonicalize bounded, aware timestamps and enforce fixture chronology."""
    for timestamp in (observed_at, retrieved_at):
        if type(timestamp) is not str or not _FIXTURE_TIMESTAMP.fullmatch(timestamp):
            raise ValueError("Invalid fixture timestamp")
    observed, retrieved = parse_utc(observed_at), parse_utc(retrieved_at)
    if not observed <= retrieved <= FIXTURE_REFERENCE_TIME:
        raise ValueError("Invalid fixture chronology")
    return observed


def validate_fixture(item: FixtureMeasurement) -> ValidatedFixture | FixtureReason:
    if (
        type(item) is not FixtureMeasurement
        or type(item.source) is not str
        or len(item.source) > 32
        or (origin := _FIXTURE_ORIGINS.get(item.source)) is None
    ):
        return FixtureReason.UNKNOWN_SOURCE
    if type(item.lineage) is not str or item.lineage != origin.lineage:
        return FixtureReason.INVALID_LINEAGE
    if type(item.location) is not str or item.location != origin.location:
        return FixtureReason.LOCATION
    if type(item.pollutant) is not str or item.pollutant != "pm25":
        return FixtureReason.POLLUTANT
    if type(item.unit) is not str or item.unit != "µg/m³":
        return FixtureReason.UNIT
    try:
        value = validate_number(item.value, 0, FIXTURE_MAX_PM25)
    except (ValueError, OverflowError):
        return FixtureReason.VALUE
    try:
        observed_at = fixture_observation_time(item.observed_at, item.retrieved_at)
    except (ValueError, OverflowError):
        return FixtureReason.CHRONOLOGY
    return ValidatedFixture(origin, observed_at, value)


def validate_primary(primary: FixtureMeasurement) -> ValidatedFixture | None:
    validated = validate_fixture(primary)
    if isinstance(validated, ValidatedFixture) and (
        FIXTURE_REFERENCE_TIME - validated.observed_at <= timedelta(hours=MAX_DATA_AGE_HOURS)
    ):
        return validated
    return None


def _outside_tolerance(low: float, high: float) -> bool:
    # Compare exact represented values so subtraction cannot round across the cutoff.
    return Fraction(high) - Fraction(low) > FIXTURE_AGREEMENT_UG_M3


def compare_fixtures(
    primary: FixtureMeasurement, candidates: tuple[FixtureMeasurement, ...],
) -> FixtureComparison:
    """Compare one complete batch. Reject overflow before inspecting candidates."""
    validated = validate_primary(primary)
    if validated is None:
        return FixtureComparison(FixtureOutcome.INSUFFICIENT, FixtureReason.INVALID_PRIMARY)
    return _compare_candidates(validated, candidates)


def _compare_candidates(
    primary: ValidatedFixture, candidates: tuple[FixtureMeasurement, ...],
) -> FixtureComparison:
    if type(candidates) is not tuple or len(candidates) > FIXTURE_MAX_EVIDENCE_RECORDS:
        return FixtureComparison(FixtureOutcome.INSUFFICIENT, FixtureReason.CAPACITY)

    observations = {primary.observation: primary.value}
    independent: list[ValidatedFixture] = []
    rejections: set[FixtureReason] = set()
    for item in candidates:
        candidate = validate_fixture(item)
        if isinstance(candidate, FixtureReason):
            rejections.add(candidate)
            continue
        if candidate.origin.location != primary.origin.location:
            rejections.add(FixtureReason.LOCATION)
            continue
        if abs(candidate.observed_at - primary.observed_at) > FIXTURE_TIME_WINDOW:
            rejections.add(FixtureReason.TIME)
            continue
        if candidate.observation in observations:
            if candidate.value != observations[candidate.observation]:
                return FixtureComparison(FixtureOutcome.CONFLICT, FixtureReason.OBSERVATION_CONFLICT)
            if candidate.observation != primary.observation:
                rejections.add(FixtureReason.DUPLICATE)
        observations[candidate.observation] = candidate.value

        if (
            candidate.origin.sensor == primary.origin.sensor
            or candidate.origin.lineage == primary.origin.lineage
        ):
            rejections.add(FixtureReason.NOT_INDEPENDENT)
            continue
        independent.append(candidate)

    if independent:
        values = [item.value for item in independent]
        disagrees = [
            _outside_tolerance(min(primary.value, value), max(primary.value, value))
            for value in values
        ]
        if _outside_tolerance(min(values), max(values)) or (any(disagrees) and not all(disagrees)):
            return FixtureComparison(FixtureOutcome.CONFLICT, FixtureReason.CANDIDATE_CONFLICT)
        if any(disagrees):
            return FixtureComparison(FixtureOutcome.DISAGREEMENT, FixtureReason.OUTSIDE_TOLERANCE)

        for field in ("sensor", "lineage"):
            if len({getattr(item.origin, field) for item in independent}) != len(independent):
                rejections.add(FixtureReason.NOT_INDEPENDENT)

    if rejections:
        # Prefer specific duplicate diagnostics, then use a stable reason-code order.
        reason = FixtureReason.DUPLICATE if FixtureReason.DUPLICATE in rejections else min(rejections)
        return FixtureComparison(FixtureOutcome.REJECTED, reason)
    if not independent:
        return FixtureComparison(FixtureOutcome.INSUFFICIENT, FixtureReason.NO_CANDIDATE)
    return FixtureComparison(FixtureOutcome.AGREEMENT, FixtureReason.WITHIN_TOLERANCE)
