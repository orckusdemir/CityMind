"""Offline quality diagnostics and accounting tests."""

from dataclasses import FrozenInstanceError

import pytest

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

from citymind.ingestion.provider_quality import (
    ProviderQualityAssessment,
    QualityIssue,
    assess_provider_quality,
)

from test_provider_router import (
    make_router,
    make_request,
    PAYLOADS,
)


PROVIDERS = tuple(ProviderId)

RATIO_FIELDS = (
    "valid_input_ratio",
    "accepted_ratio",
    "valid_accepted_ratio",
    "missing_ratio",
    "invalid_ratio",
    "quarantined_ratio",
    "excluded_ratio",
)


def make_quality(
    provider=ProviderId.IZMIR,
    **changes,
):

    return ProviderQualitySummary(
        **{
            "unit": get_provider_capability(
                provider
            ).quality_unit,
            "total": 10,
            "valid": 10,
            "missing": 0,
            "invalid": 0,
            "quarantined": 0,
            **changes,
        }
    )


def assess(
    provider=ProviderId.IZMIR,
    *,
    quality=None,
    truncation=False,
):

    if quality is None:
        quality = make_quality(provider)

    return assess_provider_quality(
        provider_id=provider,
        quality=quality,
        possible_truncation=truncation,
    )


@pytest.mark.parametrize("provider", PROVIDERS)
def test_clean_quality(provider):

    result = assess(provider)

    assert result.provider_id is provider

    assert result.numeric_status is QualityStatus.CLEAN

    assert result.valid_input_ratio == 1.0
    assert result.accepted_ratio == 1.0
    assert result.valid_accepted_ratio == 1.0

    assert result.missing_ratio == 0.0
    assert result.invalid_ratio == 0.0
    assert result.quarantined_ratio == 0.0
    assert result.excluded_ratio == 0.0

    assert result.issues == ()
    assert result.has_quality_issues is False


@pytest.mark.parametrize("provider", PROVIDERS)
def test_empty_quality(provider):

    result = assess(
        provider,
        quality=make_quality(
            provider,
            total=0,
            valid=0,
        ),
    )

    assert result.numeric_status is QualityStatus.EMPTY

    for field in RATIO_FIELDS:
        assert getattr(result, field) is None

    assert result.issues == (
        QualityIssue.EMPTY_INPUT,
    )


def test_degraded_record_accounting():

    quality = make_quality(
        total=100,
        valid=85,
        missing=8,
        invalid=3,
        quarantined=2,
        rejected=1,
        duplicates=1,
    )

    result = assess(quality=quality)

    assert result.numeric_status is QualityStatus.DEGRADED

    assert result.valid_input_ratio == 0.85
    assert result.accepted_ratio == 0.98
    assert result.valid_accepted_ratio == 0.867347

    assert result.missing_ratio == 0.08
    assert result.invalid_ratio == 0.03
    assert result.quarantined_ratio == 0.02
    assert result.excluded_ratio == 0.02

    assert result.excluded_count == 2

    assert result.issues == (
        QualityIssue.MISSING_DATA,
        QualityIssue.INVALID_DATA,
        QualityIssue.QUARANTINED_DATA,
        QualityIssue.REJECTED_RECORDS,
        QualityIssue.DUPLICATE_RECORDS,
    )


@pytest.mark.parametrize(
    "field,issue",
    [
        ("missing", QualityIssue.MISSING_DATA),
        ("invalid", QualityIssue.INVALID_DATA),
        ("quarantined", QualityIssue.QUARANTINED_DATA),
        ("rejected", QualityIssue.REJECTED_RECORDS),
        ("duplicates", QualityIssue.DUPLICATE_RECORDS),
        ("conflicts", QualityIssue.CONFLICTING_RECORDS),
    ],
)
def test_individual_quality_issue(field, issue):

    result = assess(
        quality=make_quality(
            valid=9,
            **{field: 1},
        ),
    )

    assert result.issues == (issue,)
    assert result.has_quality_issues is True
    assert result.valid_input_ratio == 0.9


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize(
    "field",
    ["missing", "invalid", "quarantined"],
)
def test_unusable_quality(provider, field):

    result = assess(
        provider,
        quality=make_quality(
            provider,
            valid=0,
            **{field: 10},
        ),
    )

    assert result.numeric_status is QualityStatus.UNUSABLE

    assert result.valid_input_ratio == 0.0
    assert result.valid_accepted_ratio == 0.0
    assert result.accepted_ratio == 1.0

    assert QualityIssue.NO_VALID_DATA in result.issues


@pytest.mark.parametrize(
    "field",
    ["rejected", "duplicates", "conflicts"],
)
def test_no_accepted_records(field):

    result = assess(
        quality=make_quality(
            valid=0,
            **{field: 10},
        ),
    )

    assert result.numeric_status is QualityStatus.UNUSABLE

    assert result.valid_input_ratio == 0.0
    assert result.accepted_ratio == 0.0
    assert result.valid_accepted_ratio is None
    assert result.excluded_ratio == 1.0


def test_ratio_rounding():

    result = assess(
        quality=make_quality(
            total=3,
            valid=1,
            missing=2,
        ),
    )

    assert result.valid_input_ratio == 0.333333
    assert result.missing_ratio == 0.666667


def test_clean_but_possibly_truncated():

    result = assess(
        ProviderId.BARCELONA,
        truncation=True,
    )

    assert result.numeric_status is QualityStatus.CLEAN
    assert result.valid_input_ratio == 1.0

    assert result.issues == (
        QualityIssue.POSSIBLE_TRUNCATION,
    )

    assert result.has_quality_issues is True
    assert result.dataset_completeness_verified is False


def test_empty_truncation_rejected():

    with pytest.raises(
        ValueError,
        match="Empty input cannot be truncated",
    ):

        assess(
            ProviderId.BARCELONA,
            quality=make_quality(
                ProviderId.BARCELONA,
                total=0,
                valid=0,
            ),
            truncation=True,
        )


@pytest.mark.parametrize(
    "provider",
    [ProviderId.IZMIR, ProviderId.VIENNA],
)
def test_unexpected_truncation_rejected(provider):

    with pytest.raises(
        ValueError,
        match="Unexpected truncation flag",
    ):

        assess(
            provider,
            truncation=True,
        )


@pytest.mark.parametrize(
    "value",
    [None, 0, 1, "true", []],
)
def test_invalid_truncation_type(value):

    with pytest.raises(TypeError):

        assess(
            ProviderId.BARCELONA,
            truncation=value,
        )


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("unit", tuple(QualityUnit))
def test_provider_quality_unit_isolation(provider, unit):

    quality = make_quality(
        provider,
        unit=unit,
    )

    expected = get_provider_capability(
        provider
    ).quality_unit

    if unit is expected:

        assert assess(
            provider,
            quality=quality,
        ).unit is unit

    else:

        with pytest.raises(
            ValueError,
            match="Provider quality unit mismatch",
        ):

            assess(
                provider,
                quality=quality,
            )


@pytest.mark.parametrize(
    "provider",
    [None, True, 1, "izmir_municipality"],
)
def test_invalid_provider_identity(provider):

    with pytest.raises(TypeError):

        assess_provider_quality(
            provider_id=provider,
            quality=make_quality(),
        )


@pytest.mark.parametrize(
    "quality",
    [None, {}, [], True, "clean"],
)
def test_invalid_quality_type(quality):

    with pytest.raises(TypeError):

        assess_provider_quality(
            provider_id=ProviderId.IZMIR,
            quality=quality,
        )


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
def test_tampered_counter_rejected(field, value):

    quality = make_quality()

    object.__setattr__(
        quality,
        field,
        value,
    )

    with pytest.raises(ValueError):

        assess(quality=quality)


def test_tampered_accounting_rejected():

    quality = make_quality()

    object.__setattr__(
        quality,
        "total",
        11,
    )

    with pytest.raises(
        ValueError,
        match="Quality accounting mismatch",
    ):

        assess(quality=quality)


def test_assessment_immutable():

    result = assess()

    with pytest.raises(FrozenInstanceError):

        result.possible_truncation = True


def test_quality_snapshot_reconstructed():

    quality = make_quality()

    result = assess(quality=quality)

    assert result.quality == quality
    assert result.quality is not quality

    object.__setattr__(
        quality,
        "total",
        99,
    )

    assert result.quality.total == 10


@pytest.mark.parametrize("provider", PROVIDERS)
def test_operational_permissions_remain_closed(provider):

    result = assess(provider)

    assert result.dataset_completeness_verified is False
    assert result.temporal_quality_verified is False
    assert result.operational_use_authorized is False
    assert result.live_alert_allowed is False


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("empty", [False, True])
def test_router_quality_integration(provider, empty):

    native = make_router().process_payload(
        PAYLOADS[provider](empty=empty),
        request=make_request(provider),
    )

    result = assess_provider_quality(
        provider_id=native.provider_id,
        quality=native.quality,
        possible_truncation=native.possible_truncation,
    )

    assert type(result) is ProviderQualityAssessment

    assert result.provider_id is native.provider_id
    assert result.unit is native.quality.unit
    assert result.quality == native.quality

    assert result.numeric_status is native.quality.status

    assert (
        result.valid_input_ratio
        == native.quality.valid_ratio
    )

    assert result.live_alert_allowed is False


@pytest.mark.parametrize("provider", PROVIDERS)
def test_deterministic_quality_assessment(provider):

    assert assess(provider) == assess(provider)
