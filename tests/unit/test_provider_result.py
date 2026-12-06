"""Offline security tests for unified provider results."""

from dataclasses import FrozenInstanceError
from datetime import date, datetime, timezone

import pytest

from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
    SourceType,
)

from citymind.ingestion.provider_result import (
    ProviderQualitySummary,
    ProviderTemporalSummary,
    ProviderRestrictions,
    QualityUnit,
    QualityStatus,
    UnifiedProviderResult,
)


NOW = datetime(
    2026, 12, 6, 12, 0,
    tzinfo=timezone.utc,
)


def make_quality(**overrides):

    values = {
        "unit": QualityUnit.RECORD,
        "total": 18,
        "valid": 15,
        "missing": 3,
        "invalid": 0,
        "quarantined": 0,
    }

    values.update(overrides)

    return ProviderQualitySummary(**values)


def make_temporal(**overrides):

    values = {
        "total": 18,
        "unverified": 18,
    }

    values.update(overrides)

    return ProviderTemporalSummary(**values)


def make_result(**overrides):

    values = {
        "request": ProviderRequest(
            provider_id=ProviderId.IZMIR,
            retrieved_at=NOW,
            now=NOW,
            requested_date=date(2026, 12, 6),
        ),
        "city_id": "izmir",
        "source_type": SourceType.PHYSICAL_MEASUREMENT,
        "quality": make_quality(),
    }

    values.update(overrides)

    return UnifiedProviderResult(**values)


def test_izmir_quality_summary():

    quality = make_quality()

    assert quality.total == 18
    assert quality.accepted == 18
    assert quality.valid == 15
    assert quality.missing == 3
    assert quality.valid_ratio == 0.833333
    assert quality.status is QualityStatus.DEGRADED


@pytest.mark.parametrize(
    "field",
    [
        "total",
        "valid",
        "missing",
        "invalid",
        "quarantined",
        "rejected",
        "duplicates",
        "conflicts",
    ],
)
@pytest.mark.parametrize(
    "value",
    [-1, True, 1.5, "1", None],
)
def test_invalid_quality_counters(field, value):

    with pytest.raises(ValueError):
        make_quality(**{field: value})


def test_quality_accounting_mismatch():

    with pytest.raises(ValueError):
        make_quality(total=19)


def test_invalid_quality_unit():

    with pytest.raises(TypeError):
        make_quality(unit="record")


def test_record_exclusion_accounting():

    quality = make_quality(
        total=21,
        rejected=1,
        duplicates=1,
        conflicts=1,
    )

    assert quality.accepted == 18
    assert quality.total == 21


@pytest.mark.parametrize(
    "unit",
    [
        QualityUnit.MEASUREMENT,
        QualityUnit.HOURLY_MEASUREMENT,
    ],
)
def test_record_exclusions_not_allowed_for_measurements(unit):

    with pytest.raises(ValueError):
        make_quality(
            unit=unit,
            total=19,
            rejected=1,
        )


@pytest.mark.parametrize(
    "total,valid,missing,status",
    [
        (0, 0, 0, QualityStatus.EMPTY),
        (3, 0, 3, QualityStatus.UNUSABLE),
        (3, 3, 0, QualityStatus.CLEAN),
        (3, 2, 1, QualityStatus.DEGRADED),
    ],
)
def test_quality_status_derivation(
    total, valid, missing, status
):

    quality = make_quality(
        total=total,
        valid=valid,
        missing=missing,
    )

    assert quality.status is status


def test_empty_quality_ratio():

    quality = make_quality(
        total=0,
        valid=0,
        missing=0,
    )

    assert quality.valid_ratio is None


def test_temporal_accounting():

    temporal = make_temporal()

    assert temporal.total == 18
    assert temporal.unverified == 18
    assert temporal.verified == 0


@pytest.mark.parametrize(
    "field",
    [
        "total",
        "verified",
        "unverified",
        "missing",
        "invalid",
    ],
)
@pytest.mark.parametrize(
    "value",
    [-1, True, 1.5, "1", None],
)
def test_invalid_temporal_counters(field, value):

    with pytest.raises(ValueError):
        make_temporal(**{field: value})


def test_temporal_accounting_mismatch():

    with pytest.raises(ValueError):
        make_temporal(total=19)


def test_izmir_result():

    result = make_result()

    assert result.provider_id is ProviderId.IZMIR
    assert result.city_id == "izmir"
    assert result.schema_version == 1


@pytest.mark.parametrize(
    "city",
    ["vienna", "barcelona", "", "unknown"],
)
def test_provider_city_mismatch(city):

    with pytest.raises(ValueError):
        make_result(city_id=city)


def test_invalid_city_type():

    with pytest.raises(TypeError):
        make_result(city_id=None)


def test_invalid_source_type():

    with pytest.raises(TypeError):
        make_result(source_type="physical_measurement")


def test_invalid_request_type():

    with pytest.raises(TypeError):
        make_result(request={})


def test_invalid_quality_type():

    with pytest.raises(TypeError):
        make_result(quality={})


def test_invalid_temporal_type():

    with pytest.raises(TypeError):
        make_result(temporal={})


def test_temporal_coverage_mismatch():

    with pytest.raises(ValueError):
        make_result(
            temporal=make_temporal(
                total=17,
                unverified=17,
            ),
        )


def test_provider_quality_unit_mismatch():

    with pytest.raises(ValueError):
        make_result(
            quality=make_quality(
                unit=QualityUnit.MEASUREMENT,
            ),
        )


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
def test_blocked_city_result(provider, city, unit):

    result = make_result(
        request=ProviderRequest(
            provider_id=provider,
            retrieved_at=NOW,
            now=NOW,
        ),
        city_id=city,
        quality=make_quality(unit=unit),
        temporal=make_temporal(),
    )

    assert result.provider_id is provider
    assert result.temporal.verified == 0
    assert not result.restrictions.live_alert_allowed
    assert not result.restrictions.historical_use_authorized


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
@pytest.mark.parametrize(
    "temporal",
    [
        None,
        ProviderTemporalSummary(
            total=18,
            verified=18,
        ),
    ],
)
def test_temporal_promotion_blocked(
    provider, city, unit, temporal
):

    with pytest.raises(ValueError):
        make_result(
            request=ProviderRequest(
                provider_id=provider,
                retrieved_at=NOW,
                now=NOW,
            ),
            city_id=city,
            quality=make_quality(unit=unit),
            temporal=temporal,
        )


def test_restrictions_fail_closed():

    restrictions = ProviderRestrictions()

    assert restrictions.network_authorized is False
    assert restrictions.live_alert_allowed is False
    assert restrictions.persistence_allowed is False
    assert restrictions.redistribution_allowed is False
    assert restrictions.historical_use_authorized is False


def test_caller_cannot_override_restrictions():

    with pytest.raises(TypeError):
        make_result(restrictions=object())


def test_restrictions_cannot_be_enabled_at_creation():

    with pytest.raises(TypeError):
        ProviderRestrictions(
            live_alert_allowed=True,
        )


def test_result_is_immutable():

    result = make_result()

    with pytest.raises(FrozenInstanceError):
        result.city_id = "vienna"


def test_quality_is_immutable():

    quality = make_quality()

    with pytest.raises(FrozenInstanceError):
        quality.valid = 18


def test_temporal_is_immutable():

    temporal = make_temporal()

    with pytest.raises(FrozenInstanceError):
        temporal.verified = 18


@pytest.mark.parametrize(
    "value",
    [1, 0, "false", None],
)
def test_invalid_truncation_flag(value):

    with pytest.raises(TypeError):
        make_result(possible_truncation=value)


def test_izmir_truncation_flag_rejected():

    with pytest.raises(ValueError):
        make_result(possible_truncation=True)


def test_barcelona_truncation_preserved():

    result = make_result(
        request=ProviderRequest(
            provider_id=ProviderId.BARCELONA,
            retrieved_at=NOW,
            now=NOW,
            requested_date=date(2026, 12, 6),
        ),
        city_id="barcelona",
        quality=make_quality(
            unit=QualityUnit.HOURLY_MEASUREMENT,
            total=24,
            valid=24,
            missing=0,
        ),
        temporal=make_temporal(
            total=24,
            unverified=24,
        ),
        possible_truncation=True,
    )

    assert result.possible_truncation is True
    assert result.quality.status is QualityStatus.CLEAN
    assert not result.restrictions.live_alert_allowed


@pytest.mark.parametrize("source_type", list(SourceType))
def test_source_classification_preserved(source_type):

    result = make_result(source_type=source_type)

    assert result.source_type is source_type
    assert not result.restrictions.live_alert_allowed
    assert not result.restrictions.historical_use_authorized
