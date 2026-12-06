"""Offline tests for the provider capability catalog."""

from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime, timezone

import pytest

from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
    SourceType,
)

from citymind.ingestion.provider_capability import (
    PayloadFormat,
    TemporalProfile,
    get_provider_capability,
    list_provider_capabilities,
    validate_result_capability,
)

from citymind.ingestion.provider_result import (
    ProviderQualitySummary,
    ProviderTemporalSummary,
    UnifiedProviderResult,
)


NOW = datetime(
    2026, 12, 6, 12, 0,
    tzinfo=timezone.utc,
)


def make_result(provider=ProviderId.IZMIR, **overrides):

    capability = get_provider_capability(provider)

    values = {
        "request": ProviderRequest(
            provider_id=provider,
            retrieved_at=NOW,
            now=NOW,
            requested_date=(
                date(2026, 12, 6)
                if capability.supports_requested_date
                else None
            ),
        ),
        "city_id": capability.city_id,
        "source_type": capability.source_type,
        "quality": ProviderQualitySummary(
            unit=capability.quality_unit,
            total=0,
            valid=0,
            missing=0,
            invalid=0,
            quarantined=0,
        ),
        "temporal": (
            None
            if provider is ProviderId.IZMIR
            else ProviderTemporalSummary(total=0)
        ),
    }

    values.update(overrides)

    return UnifiedProviderResult(**values)


def test_catalog_has_exactly_three_providers():

    capabilities = list_provider_capabilities()

    assert type(capabilities) is tuple
    assert len(capabilities) == 3

    assert {
        item.provider_id for item in capabilities
    } == set(ProviderId)


@pytest.mark.parametrize(
    "provider,city,country,format,temporal",
    [
        (
            ProviderId.IZMIR,
            "izmir",
            "TR",
            PayloadFormat.JSON,
            TemporalProfile.DAILY_DATE_ONLY,
        ),
        (
            ProviderId.VIENNA,
            "vienna",
            "AT",
            PayloadFormat.CSV,
            TemporalProfile.UNVERIFIED,
        ),
        (
            ProviderId.BARCELONA,
            "barcelona",
            "ES",
            PayloadFormat.JSON,
            TemporalProfile.HOURLY_FIELDS_UNVERIFIED,
        ),
    ],
)
def test_canonical_capabilities(
    provider, city, country, format, temporal
):

    capability = get_provider_capability(provider)

    assert capability.provider_id is provider
    assert capability.city_id == city
    assert capability.country_code == country
    assert capability.payload_format is format
    assert capability.temporal_profile is temporal

    assert (
        capability.source_type
        is SourceType.PHYSICAL_MEASUREMENT
    )


@pytest.mark.parametrize(
    "value",
    [
        "izmir_municipality",
        "vienna_municipality",
        "catalonia_xvpca",
        "open_meteo",
        "openaq",
        "unknown",
        "",
        None,
        True,
        1,
    ],
)
def test_invalid_provider_identity_rejected(value):

    with pytest.raises(TypeError):
        get_provider_capability(value)


@pytest.mark.parametrize("provider", list(ProviderId))
def test_capability_is_immutable(provider):

    capability = get_provider_capability(provider)

    with pytest.raises(FrozenInstanceError):
        capability.city_id = "unknown"


@pytest.mark.parametrize("provider", list(ProviderId))
def test_all_operational_permissions_closed(provider):

    capability = get_provider_capability(provider)

    assert capability.supports_offline_processing is True

    for name in (
        "network_authorized",
        "live_alert_allowed",
        "persistence_allowed",
        "redistribution_allowed",
        "historical_use_authorized",
        "license_verified",
        "exact_measurement_time_verified",
    ):

        assert getattr(capability, name) is False


def test_izmir_supports_observation_candidates():

    capability = get_provider_capability(
        ProviderId.IZMIR
    )

    assert capability.supports_requested_date is True
    assert capability.supports_normalized_observations is True
    assert capability.supports_historical_candidates is True


@pytest.mark.parametrize(
    "provider",
    [ProviderId.VIENNA, ProviderId.BARCELONA],
)
def test_other_city_observation_promotion_blocked(provider):

    capability = get_provider_capability(provider)

    assert capability.supports_normalized_observations is False
    assert capability.supports_historical_candidates is False


@pytest.mark.parametrize("provider", list(ProviderId))
def test_valid_empty_result(provider):

    assert validate_result_capability(
        make_result(provider)
    ) is None


@pytest.mark.parametrize("provider", list(ProviderId))
@pytest.mark.parametrize(
    "source",
    [SourceType.MODEL_ESTIMATE, SourceType.UNKNOWN],
)
def test_source_misclassification_rejected(provider, source):

    result = make_result(
        provider,
        source_type=source,
    )

    with pytest.raises(
        ValueError,
        match="Provider source type mismatch",
    ):
        validate_result_capability(result)


@pytest.mark.parametrize(
    "provider",
    [ProviderId.IZMIR, ProviderId.BARCELONA],
)
def test_required_date_missing(provider):

    result = make_result(provider)

    result = replace(
        result,
        request=replace(
            result.request,
            requested_date=None,
        ),
    )

    with pytest.raises(
        ValueError,
        match="Requested date required",
    ):
        validate_result_capability(result)


def test_vienna_requested_date_unsupported():

    result = make_result(ProviderId.VIENNA)

    result = replace(
        result,
        request=replace(
            result.request,
            requested_date=date(2026, 12, 6),
        ),
    )

    with pytest.raises(
        ValueError,
        match="Requested date unsupported",
    ):
        validate_result_capability(result)


def test_izmir_incomplete_observation_coverage():

    result = make_result()

    result = replace(
        result,
        quality=replace(
            result.quality,
            total=1,
            valid=1,
        ),
    )

    with pytest.raises(
        ValueError,
        match="Incomplete observation coverage",
    ):
        validate_result_capability(result)


def test_unverified_izmir_temporal_promotion_rejected():

    result = make_result()

    result = replace(
        result,
        quality=replace(
            result.quality,
            total=1,
            valid=1,
        ),
        temporal=ProviderTemporalSummary(
            total=1,
            verified=1,
        ),
    )

    with pytest.raises(ValueError):
        validate_result_capability(result)


@pytest.mark.parametrize(
    "value",
    [None, {}, [], "result", True, 1],
)
def test_invalid_result_type(value):

    with pytest.raises(TypeError):
        validate_result_capability(value)


def test_modified_capability_does_not_change_catalog():

    original = get_provider_capability(
        ProviderId.IZMIR
    )

    modified = replace(
        original,
        source_type=SourceType.MODEL_ESTIMATE,
    )

    assert modified.source_type is SourceType.MODEL_ESTIMATE

    assert (
        get_provider_capability(
            ProviderId.IZMIR
        ).source_type
        is SourceType.PHYSICAL_MEASUREMENT
    )
