"""Offline local-calendar freshness regression tests."""

from datetime import date, datetime, timedelta, timezone

import pytest

from citymind.ingestion.izmir_pipeline import (
    process_izmir_payload,
)

from citymind.ingestion.observation_freshness import (
    assess_observation_freshness,
)

from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
)

from citymind.ingestion.provider_observation import (
    ProviderObservation,
)


def make_now(hour, minute=0):

    return datetime(
        2026, 12, 6, hour, minute,
        tzinfo=timezone.utc,
    )


def record(day):

    return {
        "OlcumTarihi": f"2026-12-{day:02d}T00:00:00",
        "BolgeId": 6,
        "BolgeAdi": "Synthetic Region",
        "OlcumDegeri": "11",
        "GazId": 1,
        "GazAdi": "PM10",
    }


def process(day, requested_day, now):

    return process_izmir_payload(
        [record(day)],
        requested_date=date(
            2026, 12, requested_day
        ),
        retrieved_at=now,
        now=now,
    )


@pytest.mark.parametrize(
    "hour,minute,day,requested_day,historical",
    [
        (20, 59, 6, 6, False),
        (21, 0, 6, 7, True),
        (21, 0, 7, 7, False),
        (22, 30, 7, 7, False),
        (23, 59, 6, 7, True),
        (23, 59, 7, 7, False),
    ],
)
def test_pipeline_local_midnight(
    hour,
    minute,
    day,
    requested_day,
    historical,
):

    now = make_now(hour, minute)

    result = process(
        day,
        requested_day,
        now,
    )

    assert result.quality.valid_count == 1

    item = result.assessed_observations[0]

    assert item.freshness.status == "unknown"
    assert item.freshness.age_seconds is None

    assert (
        item.freshness.eligible_for_historical_analysis
        is historical
    )

    assert item.freshness.eligible_for_live_alert is False
    assert result.live_alert_candidates == ()

    assert len(
        result.historical_candidates
    ) == int(historical)


@pytest.mark.parametrize(
    "day,historical,delay",
    [
        (5, True, 2),
        (6, True, 1),
        (7, False, 0),
    ],
)
def test_provider_observation_local_calendar(
    day,
    historical,
    delay,
):

    now = make_now(22, 30)

    request = ProviderRequest(
        provider_id=ProviderId.IZMIR,
        requested_date=date(2026, 12, 7),
        retrieved_at=now,
        now=now,
    )

    result = process(day, 7, now)

    item = ProviderObservation(
        request=request,
        observation=(
            result.assessed_observations[0].observation
        ),
    )

    assert item.reporting_delay_days == delay
    assert item.freshness.status == "unknown"
    assert item.freshness.age_seconds is None

    assert (
        item.freshness.eligible_for_historical_analysis
        is historical
    )

    assert item.eligible_for_live_alert is False


def test_future_local_observation_remains_blocked():

    now = make_now(20, 59)

    observation = process(
        7,
        7,
        make_now(22),
    ).assessed_observations[0].observation

    observation = observation.model_copy(
        update={"retrieved_at": now}
    )

    freshness = assess_observation_freshness(
        observation,
        now=now,
    )

    assert freshness.status == "future"

    assert (
        freshness.eligible_for_historical_analysis
        is False
    )

    assert freshness.eligible_for_live_alert is False


def test_future_retrieval_remains_blocked():

    now = make_now(22, 30)

    observation = process(
        6,
        7,
        now,
    ).assessed_observations[0].observation

    observation = observation.model_copy(
        update={
            "retrieved_at": now + timedelta(seconds=1)
        }
    )

    freshness = assess_observation_freshness(
        observation,
        now=now,
    )

    assert freshness.status == "future"

    assert freshness.reason == (
        "future_retrieval_timestamp"
    )

    assert (
        freshness.eligible_for_historical_analysis
        is False
    )

    assert freshness.eligible_for_live_alert is False


def test_nonvalid_observation_remains_unusable():

    now = make_now(22, 30)

    raw = record(6)
    raw["OlcumDegeri"] = None

    result = process_izmir_payload(
        [raw],
        requested_date=date(2026, 12, 7),
        retrieved_at=now,
        now=now,
    )

    item = result.assessed_observations[0]

    assert item.freshness.status == "unusable"
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()


def test_equivalent_assessment_instants():

    now = make_now(22, 30)

    observation = process(
        6,
        7,
        now,
    ).assessed_observations[0].observation

    offset_now = now.astimezone(
        timezone(timedelta(hours=3))
    )

    assert assess_observation_freshness(
        observation,
        now=now,
    ) == assess_observation_freshness(
        observation,
        now=offset_now,
    )
