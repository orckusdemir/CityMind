"""Security tests for common provider observations."""

from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

import pytest

from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
    SourceType,
)

from citymind.ingestion.provider_observation import (
    ProviderObservation,
    ProviderProvenance,
)

from citymind.ingestion.provider_result import (
    ProviderQualitySummary,
    ProviderTemporalSummary,
    QualityUnit,
    UnifiedProviderResult,
)

from citymind.ingestion.observation_schema import (
    NormalizedAirQualityObservation,
)

from citymind.ingestion.observation_identity import (
    observation_identity,
)


NOW = datetime(
    2026, 12, 6, 12, 0,
    tzinfo=timezone.utc,
)

REQUESTED = date(2026, 12, 6)

OBSERVED = date(2026, 12, 3)


def make_request(**overrides):

    values = {
        "provider_id": ProviderId.IZMIR,
        "requested_date": REQUESTED,
        "retrieved_at": NOW,
        "now": NOW,
    }

    values.update(overrides)

    return ProviderRequest(**values)


def make_observation(**overrides):

    values = {
        "city_id": "izmir",
        "country_code": "TR",
        "provider_id": "izmir_municipality",
        "source_type": "physical_measurement",
        "region_id": "region-1",
        "region_name": "Synthetic Region",
        "pollutant": "pm10",
        "value": 25.0,
        "observation_date": OBSERVED,
        "requested_date": REQUESTED,
        "retrieved_at": NOW,
        "averaging_period": "daily",
        "quality_status": "valid",
        "source_url": (
            "https://openapi.izmir.bel.tr"
            "/api/ibb/cevre/havadegerleri/"
            "2026-12-06"
        ),
    }

    values.update(overrides)

    return NormalizedAirQualityObservation(**values)


def make_item():

    return ProviderObservation(
        observation=make_observation(),
        request=make_request(),
    )


def make_quality(**overrides):

    values = {
        "unit": QualityUnit.RECORD,
        "total": 1,
        "valid": 1,
        "missing": 0,
        "invalid": 0,
        "quarantined": 0,
    }

    values.update(overrides)

    return ProviderQualitySummary(**values)


def make_result(**overrides):

    values = {
        "request": make_request(),
        "city_id": "izmir",
        "source_type": SourceType.PHYSICAL_MEASUREMENT,
        "quality": make_quality(),
        "observations": (make_item(),),
    }

    values.update(overrides)

    return UnifiedProviderResult(**values)


def test_identity_is_derived():

    item = make_item()

    assert item.observation_id == observation_identity(
        item.observation
    )


def test_reporting_delay():

    assert make_item().reporting_delay_days == 3


def test_daily_measurement_freshness_unknown():

    item = make_item()

    assert item.freshness.status == "unknown"
    assert item.freshness.age_seconds is None
    assert item.freshness.eligible_for_live_alert is False


def test_historical_candidate_is_not_authorization():

    result = make_result()

    assert len(result.historical_candidates) == 1
    assert result.restrictions.historical_use_authorized is False


def test_live_alert_candidates_empty():

    result = make_result()

    assert result.live_alert_candidates == ()
    assert result.restrictions.live_alert_allowed is False


def test_normalized_observations():

    result = make_result()

    assert result.normalized_observations == (
        result.observations[0].observation,
    )

    assert result.observation_coverage_complete is True


def test_metadata_only_result_not_complete():

    result = make_result(observations=())

    assert result.observation_coverage_complete is False
    assert result.normalized_observations == ()


def test_provenance_is_not_license_approval():

    provenance = make_result().provenance

    assert provenance.provider_id is ProviderId.IZMIR
    assert provenance.retrieved_at == NOW
    assert provenance.remote_origin_verified is False
    assert provenance.license_verified is False


def test_invalid_provenance_request():

    with pytest.raises(TypeError):
        ProviderProvenance(request={})


def test_missing_requested_date_rejected():

    with pytest.raises(ValueError):
        ProviderObservation(
            observation=make_observation(),
            request=make_request(requested_date=None),
        )


@pytest.mark.parametrize(
    "provider",
    [ProviderId.VIENNA, ProviderId.BARCELONA],
)
def test_other_provider_promotion_blocked(provider):

    with pytest.raises(ValueError):
        ProviderObservation(
            observation=make_observation(),
            request=make_request(provider_id=provider),
        )


@pytest.mark.parametrize(
    "update",
    [
        {"provider_id": "unknown"},
        {"city_id": "vienna"},
        {"country_code": "AT"},
        {"source_type": "model_estimate"},
        {"source_url": "https://example.com"},
        {"eligible_for_live_alert": True},
        {"value": float("nan")},
        {"value": -1.0},
        {"value": True},
        {"requested_date": None},
        {"averaging_period": "1h"},
        {"station_id": "fake-station"},
        {"measured_at": NOW},
        {"retrieved_at": NOW - timedelta(seconds=1)},
    ],
)
def test_unvalidated_model_copy_rejected(update):

    observation = make_observation().model_copy(
        update=update
    )

    with pytest.raises(ValueError):
        ProviderObservation(
            observation=observation,
            request=make_request(),
        )


def test_invalid_observation_type():

    with pytest.raises(TypeError):
        ProviderObservation(
            observation={},
            request=make_request(),
        )


def test_invalid_request_type():

    with pytest.raises(TypeError):
        ProviderObservation(
            observation=make_observation(),
            request={},
        )


def test_mutable_collection_rejected():

    with pytest.raises(TypeError):
        make_result(observations=[make_item()])


def test_duplicate_observation_rejected():

    item = make_item()

    with pytest.raises(ValueError):
        make_result(
            observations=(item, item),
            quality=make_quality(total=2, valid=2),
        )


def test_observation_coverage_mismatch():

    with pytest.raises(ValueError):
        make_result(
            quality=make_quality(total=2, valid=2),
        )


def test_quality_mismatch():

    with pytest.raises(ValueError):
        make_result(
            quality=make_quality(valid=0, missing=1),
        )


def test_request_context_mismatch():

    request = make_request(
        now=NOW + timedelta(seconds=1)
    )

    with pytest.raises(ValueError):
        make_result(request=request)


@pytest.mark.parametrize(
    "source",
    [SourceType.MODEL_ESTIMATE, SourceType.UNKNOWN],
)
def test_observation_source_mismatch(source):

    with pytest.raises(ValueError):
        make_result(source_type=source)


@pytest.mark.parametrize(
    "provider,city,unit",
    [
        (
            ProviderId.VIENNA,
            "vienna",
            QualityUnit.MEASUREMENT,
        ),
        (
            ProviderId.BARCELONA,
            "barcelona",
            QualityUnit.HOURLY_MEASUREMENT,
        ),
    ],
)
def test_result_promotion_blocked(provider, city, unit):

    with pytest.raises(ValueError):
        make_result(
            request=make_request(provider_id=provider),
            city_id=city,
            quality=make_quality(unit=unit),
            temporal=ProviderTemporalSummary(
                total=1,
                unverified=1,
            ),
        )


def test_missing_observation_not_historical_candidate():

    item = ProviderObservation(
        observation=make_observation(
            value=None,
            quality_status="missing",
        ),
        request=make_request(),
    )

    result = make_result(
        observations=(item,),
        quality=make_quality(valid=0, missing=1),
    )

    assert item.freshness.status == "unusable"
    assert result.historical_candidates == ()


def test_same_day_observation_not_historical_candidate():

    item = ProviderObservation(
        observation=make_observation(
            observation_date=REQUESTED,
        ),
        request=make_request(),
    )

    result = make_result(observations=(item,))

    assert item.reporting_delay_days == 0
    assert item.freshness.status == "unknown"
    assert result.historical_candidates == ()


def test_replaced_result_is_revalidated():

    result = make_result()

    with pytest.raises(ValueError):
        replace(result, city_id="vienna")
