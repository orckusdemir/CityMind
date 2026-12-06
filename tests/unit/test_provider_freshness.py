"""Offline provider freshness diagnostics."""

from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime, timezone

import pytest

from citymind.ingestion.provider_interface import (
    ProviderId,
)

from citymind.ingestion.provider_capability import (
    TemporalProfile,
)

from citymind.ingestion.provider_result import (
    ProviderTemporalSummary,
)

from citymind.ingestion.provider_freshness import (
    ProviderFreshnessAssessment,
    ProviderFreshnessStatus,
    assess_provider_freshness,
)

from test_provider_router import (
    make_router,
    make_request,
    izmir_payload,
    PAYLOADS,
)


PROVIDERS = tuple(ProviderId)


def routed(provider, empty=False, **changes):

    return make_router().process_payload(
        PAYLOADS[provider](empty=empty),
        request=make_request(
            provider,
            **changes,
        ),
    )


@pytest.mark.parametrize("provider", PROVIDERS)
def test_valid_data_freshness_unknown(provider):

    result = assess_provider_freshness(
        routed(provider)
    )

    assert type(result) is ProviderFreshnessAssessment

    assert result.provider_id is provider

    assert (
        result.status
        is ProviderFreshnessStatus.UNKNOWN
    )

    assert result.exact_measurement_age_seconds is None
    assert result.freshness_verified is False


@pytest.mark.parametrize("provider", PROVIDERS)
def test_empty_provider_freshness(provider):

    result = assess_provider_freshness(
        routed(provider, empty=True)
    )

    assert (
        result.status
        is ProviderFreshnessStatus.EMPTY
    )

    assert result.reporting_delays_days == ()
    assert result.calendar_ages_days == ()

    assert result.minimum_reporting_delay_days is None
    assert result.maximum_reporting_delay_days is None
    assert result.maximum_calendar_age_days is None

    assert result.date_only_valid_count == 0
    assert result.delayed_valid_count == 0
    assert result.historical_candidate_count == 0


@pytest.mark.parametrize(
    "provider,profile",
    [
        (
            ProviderId.IZMIR,
            TemporalProfile.DAILY_DATE_ONLY,
        ),
        (
            ProviderId.VIENNA,
            TemporalProfile.UNVERIFIED,
        ),
        (
            ProviderId.BARCELONA,
            TemporalProfile.HOURLY_FIELDS_UNVERIFIED,
        ),
    ],
)
def test_temporal_profile_preserved(provider, profile):

    result = assess_provider_freshness(
        routed(provider)
    )

    assert result.temporal_profile is profile


@pytest.mark.parametrize("delay", [0, 1, 2, 3])
def test_izmir_reporting_delay(delay):

    native = routed(
        ProviderId.IZMIR,
        requested_date=date(
            2026, 12, 3 + delay
        ),
    )

    result = assess_provider_freshness(native)

    assert result.reporting_delays_days == (delay,)

    assert result.minimum_reporting_delay_days == delay
    assert result.maximum_reporting_delay_days == delay

    assert result.delayed_valid_count == int(delay > 0)

    assert result.calendar_ages_days == (3,)
    assert result.maximum_calendar_age_days == 3

    assert result.exact_measurement_age_seconds is None

    assert (
        result.status
        is ProviderFreshnessStatus.UNKNOWN
    )


def test_reporting_delay_differs_from_calendar_age():

    result = assess_provider_freshness(
        routed(ProviderId.IZMIR)
    )

    assert result.maximum_reporting_delay_days == 0
    assert result.maximum_calendar_age_days == 3

    assert result.historical_candidate_count == 1
    assert result.historical_use_authorized is False


def test_izmir_mixed_reporting_delays():

    payload = izmir_payload()

    second = dict(payload[0])

    second["BolgeId"] = 7
    second["BolgeAdi"] = "Synthetic Region 2"
    second["OlcumTarihi"] = "2026-12-02T00:00:00"

    payload.append(second)

    native = make_router().process_payload(
        payload,
        request=make_request(
            ProviderId.IZMIR,
            requested_date=date(2026, 12, 6),
        ),
    )

    result = assess_provider_freshness(native)

    assert sorted(
        result.reporting_delays_days
    ) == [3, 4]

    assert result.minimum_reporting_delay_days == 3
    assert result.maximum_reporting_delay_days == 4

    assert result.delayed_valid_count == 2
    assert result.date_only_valid_count == 2


def test_izmir_local_calendar_boundary():

    now = datetime(
        2026, 12, 3, 21, 30,
        tzinfo=timezone.utc,
    )

    native = routed(
        ProviderId.IZMIR,
        retrieved_at=now,
        now=now,
    )

    result = assess_provider_freshness(native)

    # UTC December 3, Istanbul December 4.

    assert result.calendar_ages_days == (1,)
    assert result.reporting_delays_days == (0,)
    assert result.historical_candidate_count == 1


def test_izmir_same_local_day():

    now = datetime(
        2026, 12, 3, 12,
        tzinfo=timezone.utc,
    )

    result = assess_provider_freshness(
        routed(
            ProviderId.IZMIR,
            retrieved_at=now,
            now=now,
        )
    )

    assert result.calendar_ages_days == (0,)
    assert result.reporting_delays_days == (0,)
    assert result.historical_candidate_count == 0

    assert (
        result.status
        is ProviderFreshnessStatus.UNKNOWN
    )


@pytest.mark.parametrize(
    "provider",
    [ProviderId.VIENNA, ProviderId.BARCELONA],
)
def test_unverified_city_delay_not_inferred(provider):

    native = routed(provider)

    result = assess_provider_freshness(native)

    assert result.reporting_delays_days == ()
    assert result.calendar_ages_days == ()

    assert result.maximum_reporting_delay_days is None
    assert result.maximum_calendar_age_days is None

    assert result.date_only_valid_count == 0
    assert result.historical_candidate_count == 0

    assert result.temporal_summary == native.temporal
    assert result.temporal_summary.verified == 0

    assert (
        result.temporal_summary.unverified
        == native.quality.total
    )


def test_izmir_has_no_native_temporal_summary():

    result = assess_provider_freshness(
        routed(ProviderId.IZMIR)
    )

    assert result.temporal_summary is None
    assert result.date_only_valid_count == 1


@pytest.mark.parametrize("provider", PROVIDERS)
def test_operational_permissions_closed(provider):

    result = assess_provider_freshness(
        routed(provider)
    )

    assert result.exact_measurement_time_verified is False
    assert result.freshness_verified is False
    assert result.historical_use_authorized is False
    assert result.operational_use_authorized is False
    assert result.live_alert_allowed is False


@pytest.mark.parametrize(
    "invalid_result",
    [None, {}, [], True, "invalid"],
)
def test_invalid_result_type(invalid_result):

    with pytest.raises(TypeError):

        assess_provider_freshness(
            invalid_result
        )


@pytest.mark.parametrize("provider", PROVIDERS)
def test_quality_tampering_rejected(provider):

    native = routed(provider)

    object.__setattr__(
        native.quality,
        "total",
        native.quality.total + 1,
    )

    with pytest.raises(ValueError):

        assess_provider_freshness(native)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_verified_temporal_promotion_rejected(provider):

    native = routed(provider)

    object.__setattr__(
        native,
        "temporal",
        ProviderTemporalSummary(
            total=native.quality.accepted,
            verified=native.quality.accepted,
        ),
    )

    with pytest.raises(ValueError):

        assess_provider_freshness(native)


@pytest.mark.parametrize(
    "provider",
    [ProviderId.VIENNA, ProviderId.BARCELONA],
)
def test_temporal_accounting_tampering(provider):

    native = routed(provider)

    object.__setattr__(
        native.temporal,
        "total",
        native.temporal.total + 1,
    )

    with pytest.raises(ValueError):

        assess_provider_freshness(native)


def test_incomplete_izmir_observations_rejected():

    native = routed(ProviderId.IZMIR)

    object.__setattr__(
        native,
        "observations",
        (),
    )

    with pytest.raises(ValueError):

        assess_provider_freshness(native)


def test_unexpected_izmir_temporal_summary_rejected():

    native = routed(ProviderId.IZMIR)

    object.__setattr__(
        native,
        "temporal",
        ProviderTemporalSummary(
            total=native.quality.accepted,
            unverified=native.quality.accepted,
        ),
    )

    with pytest.raises(ValueError):

        assess_provider_freshness(native)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_freshness_snapshot_reconstructed(provider):

    native = routed(provider)

    result = assess_provider_freshness(native)

    assert result.result == native
    assert result.result is not native

    assert result.result.request is not native.request
    assert result.result.quality is not native.quality

    if native.temporal is not None:

        assert (
            result.result.temporal
            is not native.temporal
        )

    for new, old in zip(
        result.result.observations,
        native.observations,
    ):

        assert new is not old
        assert new.observation is not old.observation


@pytest.mark.parametrize("provider", PROVIDERS)
def test_invalid_restrictions_rejected(provider):

    native = routed(provider)

    object.__setattr__(
        native,
        "restrictions",
        {},
    )

    with pytest.raises(TypeError):

        assess_provider_freshness(native)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_tampered_request_rejected(provider):

    native = routed(provider)

    object.__setattr__(
        native.request,
        "provider_id",
        provider.value,
    )

    with pytest.raises(TypeError):

        assess_provider_freshness(native)


def test_observation_request_mismatch_rejected():

    native = routed(ProviderId.IZMIR)

    item = native.observations[0]

    modified = replace(
        item.request,
        now=datetime(
            2026, 12, 7, 12,
            tzinfo=timezone.utc,
        ),
    )

    object.__setattr__(
        item,
        "request",
        modified,
    )

    with pytest.raises(ValueError):

        assess_provider_freshness(native)


def test_assessment_immutable():

    result = assess_provider_freshness(
        routed(ProviderId.IZMIR)
    )

    with pytest.raises(FrozenInstanceError):

        result.result = None


@pytest.mark.parametrize("provider", PROVIDERS)
def test_deterministic_freshness(provider):

    native = routed(provider)

    assert (
        assess_provider_freshness(native)
        == assess_provider_freshness(native)
    )
