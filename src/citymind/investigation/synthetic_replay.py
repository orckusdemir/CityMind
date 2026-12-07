"""In-memory fixture replay with no operational evidence or writer interfaces."""

from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum

from citymind.ingestion.data_quality import MAX_DATA_AGE_HOURS
from citymind.ingestion.schemas import WeatherMeasurement
from citymind.investigation.fixture_comparison import (
    FIXTURE_MAX_EVIDENCE_RECORDS,
    FixtureComparison,
    FixtureMeasurement,
    FixtureOutcome,
    FixtureReason,
    ValidatedFixture,
    _compare_candidates,
    fixture_observation_time,
    validate_fixture,
    validate_primary,
)
from citymind.investigation.normalizer import validate_number
from citymind.runtime.budget import RuntimeBudget
from citymind.runtime.config import RuntimeLimits
from citymind.runtime.context import get_active_budget


@dataclass(frozen=True, slots=True)
class FixtureWeather:
    location: str
    observed_at: str
    retrieved_at: str
    temperature_c: int | float
    humidity_percent: int | float
    wind_speed_kmh: int | float


@dataclass(frozen=True, slots=True)
class FixtureContext:
    weather_valid: bool
    history_valid: bool


class ReplayReason(StrEnum):
    INCOMPLETE_CONTEXT = "incomplete_fixture_context"


@dataclass(frozen=True, slots=True)
class SyntheticReplayResult:
    outcome: FixtureOutcome
    reason: FixtureReason | ReplayReason
    context: FixtureContext | None = None
    comparison: FixtureComparison | None = None


def _valid_weather(primary: ValidatedFixture, weather: FixtureWeather | None) -> bool:
    if (
        type(weather) is not FixtureWeather
        or type(weather.location) is not str
        or weather.location != primary.origin.location
    ):
        return False
    try:
        observed_at = fixture_observation_time(weather.observed_at, weather.retrieved_at)
        WeatherMeasurement(
            time=observed_at,
            temperature_2m=validate_number(weather.temperature_c, -100, 70),
            relative_humidity_2m=validate_number(weather.humidity_percent, 0, 100),
            wind_speed_10m=validate_number(weather.wind_speed_kmh, 0, 500),
        )
    except (ValueError, OverflowError):
        return False
    return abs(observed_at - primary.observed_at) <= timedelta(hours=1)


def _valid_history(primary: ValidatedFixture, history: FixtureMeasurement | None) -> bool:
    if history is None:
        return False
    validated = validate_fixture(history)
    return (
        isinstance(validated, ValidatedFixture)
        and validated.origin == primary.origin
        and timedelta(0) < primary.observed_at - validated.observed_at
        <= timedelta(hours=MAX_DATA_AGE_HOURS)
    )


def run_synthetic_replay(
    primary: FixtureMeasurement,
    candidates: tuple[FixtureMeasurement, ...],
    *,
    weather: FixtureWeather | None,
    history: FixtureMeasurement | None,
) -> SyntheticReplayResult:
    """Run up to three in-memory stages. Hard runtime failures propagate."""
    budget = get_active_budget()
    if budget is None:
        budget = RuntimeBudget(RuntimeLimits())

    budget.consume_agent_step()
    validated = validate_primary(primary)
    if validated is None:
        budget.ensure_active()
        return SyntheticReplayResult(FixtureOutcome.INSUFFICIENT, FixtureReason.INVALID_PRIMARY)

    if type(candidates) is not tuple or (
        len(candidates) + int(weather is not None) + int(history is not None)
        > FIXTURE_MAX_EVIDENCE_RECORDS
    ):
        budget.ensure_active()
        return SyntheticReplayResult(FixtureOutcome.INSUFFICIENT, FixtureReason.CAPACITY)

    budget.consume_agent_step()
    context = FixtureContext(_valid_weather(validated, weather), _valid_history(validated, history))

    budget.consume_agent_step()
    comparison = _compare_candidates(validated, candidates)
    budget.ensure_active()
    if comparison.outcome == FixtureOutcome.AGREEMENT and not (
        context.weather_valid and context.history_valid
    ):
        return SyntheticReplayResult(
            FixtureOutcome.INSUFFICIENT, ReplayReason.INCOMPLETE_CONTEXT, context, comparison,
        )
    return SyntheticReplayResult(comparison.outcome, comparison.reason, context, comparison)
