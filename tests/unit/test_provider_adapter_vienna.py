"""Offline Vienna adapter integration and security tests."""

from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime, timezone

import pytest

from citymind.ingestion.provider_adapters.vienna import (
    ViennaAdapter,
)

from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
    SourceType,
)

from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
    LicensePolicyViolation,
)

from citymind.ingestion.provider_result import (
    QualityStatus,
    QualityUnit,
    UnifiedProviderResult,
)

from citymind.ingestion.vienna_csv_parser import (
    COLUMN_COUNT,
    EXPECTED_COLUMNS,
    EXPECTED_PERIODS,
    EXPECTED_UNITS,
    POLLUTANT_COLUMNS,
    ViennaCSVError,
)

from citymind.ingestion.vienna_pipeline import (
    process_vienna_payload,
)


NOW = datetime(
    2026, 12, 6, 12,
    tzinfo=timezone.utc,
)

MODULE = "citymind.ingestion.provider_adapters.vienna"


def station_row(
    station="TEST",
    raw="12,5",
    timestamp="04.12.2026, 13:30",
):

    row = [""] * COLUMN_COUNT
    row[0] = station

    for column in POLLUTANT_COLUMNS:
        row[column.timestamp_index] = timestamp
        row[column.value_index] = raw

    return row


def payload(rows):

    headers = [
        "Lumes;v2.10;04.12.26-13:30:00",
        ";".join(EXPECTED_COLUMNS),
        ";".join(EXPECTED_PERIODS),
        ";".join(EXPECTED_UNITS),
    ]

    lines = headers + [
        ";".join(row) for row in rows
    ]

    return (
        "\n".join(lines) + "\n"
    ).encode("cp1252")


def make_request(**changes):

    return ProviderRequest(
        **{
            "provider_id": ProviderId.VIENNA,
            "requested_date": None,
            "retrieved_at": NOW,
            "now": NOW,
            **changes,
        }
    )


def make_adapter():

    return ViennaAdapter(
        origin=DataOrigin.SYNTHETIC_FIXTURE,
        purpose=DataUsagePurpose.OFFLINE_TEST,
    )


def process(data, **changes):

    return make_adapter().process_payload(
        data,
        request=make_request(**changes),
    )


def test_canonical_identity():

    adapter = make_adapter()

    assert adapter.provider_id is ProviderId.VIENNA

    assert (
        adapter.source_type
        is SourceType.PHYSICAL_MEASUREMENT
    )


def test_immutable_adapter():

    adapter = make_adapter()

    with pytest.raises(FrozenInstanceError):
        adapter.origin = DataOrigin.REAL_PROVIDER


def test_origin_and_purpose_required():

    with pytest.raises(TypeError):
        ViennaAdapter()


@pytest.mark.parametrize(
    "origin",
    [DataOrigin.REAL_PROVIDER, DataOrigin.UNKNOWN],
)
def test_unapproved_origin_blocked(origin):

    with pytest.raises(LicensePolicyViolation):

        ViennaAdapter(
            origin=origin,
            purpose=DataUsagePurpose.OFFLINE_TEST,
        )


@pytest.mark.parametrize(
    "purpose",
    [
        purpose
        for purpose in DataUsagePurpose
        if purpose is not DataUsagePurpose.OFFLINE_TEST
    ],
)
def test_unapproved_purpose_blocked(purpose):

    with pytest.raises(LicensePolicyViolation):

        ViennaAdapter(
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose=purpose,
        )


@pytest.mark.parametrize(
    "origin",
    [None, True, "synthetic_fixture", 1],
)
def test_invalid_origin_type(origin):

    with pytest.raises(TypeError):

        ViennaAdapter(
            origin=origin,
            purpose=DataUsagePurpose.OFFLINE_TEST,
        )


@pytest.mark.parametrize(
    "purpose",
    [None, True, "offline_test", 1],
)
def test_invalid_purpose_type(purpose):

    with pytest.raises(TypeError):

        ViennaAdapter(
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose=purpose,
        )


@pytest.mark.parametrize(
    "provider",
    [ProviderId.IZMIR, ProviderId.BARCELONA],
)
def test_cross_provider_request_blocked(provider):

    with pytest.raises(
        ValueError,
        match="Provider request mismatch",
    ):

        process(
            payload([station_row()]),
            provider_id=provider,
        )


@pytest.mark.parametrize(
    "invalid_request",
    [None, {}, True, "invalid"],
)
def test_invalid_request_type(invalid_request):

    with pytest.raises(TypeError):

        make_adapter().process_payload(
            payload([station_row()]),
            request=invalid_request,
        )


def test_requested_date_unsupported():

    with pytest.raises(
        ValueError,
        match="Vienna requested date unsupported",
    ):

        process(
            payload([station_row()]),
            requested_date=date(2026, 12, 4),
        )


@pytest.mark.parametrize(
    "invalid_payload",
    [
        None,
        {},
        [],
        "invalid",
        bytearray(b"invalid"),
        memoryview(b"invalid"),
        True,
        1,
    ],
)
def test_invalid_payload_type(invalid_payload):

    with pytest.raises(ViennaCSVError):
        process(invalid_payload)


@pytest.mark.parametrize(
    "invalid_payload",
    [b"", b"invalid", b"\x00"],
)
def test_malformed_csv_rejected(invalid_payload):

    with pytest.raises(ViennaCSVError):
        process(invalid_payload)


def test_empty_payload():

    result = process(payload([]))

    assert type(result) is UnifiedProviderResult
    assert result.quality.total == 0
    assert result.quality.status is QualityStatus.EMPTY
    assert result.quality.valid_ratio is None
    assert result.temporal.total == 0
    assert result.temporal.verified == 0
    assert result.observations == ()


def test_single_station_mapping():

    result = process(payload([station_row()]))

    assert type(result) is UnifiedProviderResult
    assert result.provider_id is ProviderId.VIENNA
    assert result.city_id == "vienna"

    assert result.quality.unit is QualityUnit.MEASUREMENT
    assert result.quality.total == 11
    assert result.quality.valid == 11
    assert result.quality.valid_ratio == 1.0
    assert result.quality.status is QualityStatus.CLEAN

    assert result.temporal.total == 11
    assert result.temporal.unverified == 11
    assert result.temporal.verified == 0

    assert result.observations == ()
    assert result.normalized_observations == ()
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()


def test_multiple_station_mapping():

    result = process(payload([
        station_row("TEST1"),
        station_row("TEST2"),
    ]))

    assert result.quality.total == 22
    assert result.quality.valid == 22
    assert result.temporal.unverified == 22


def test_duplicate_station_rejected():

    with pytest.raises(ViennaCSVError):

        process(payload([
            station_row("TEST"),
            station_row("TEST"),
        ]))


def test_degraded_numeric_mapping():

    row = station_row()

    row[9] = "NE"
    row[11] = "invalid"
    row[22] = "-3,35"

    result = process(payload([row]))

    assert result.quality.total == 11
    assert result.quality.valid == 8
    assert result.quality.missing == 1
    assert result.quality.invalid == 1
    assert result.quality.quarantined == 1

    assert result.quality.status is QualityStatus.DEGRADED
    assert result.quality.valid_ratio == round(8 / 11, 6)


@pytest.mark.parametrize(
    "raw",
    ["", "NE", "invalid", "-3,35"],
)
def test_unusable_numeric_mapping(raw):

    result = process(
        payload([station_row(raw=raw)])
    )

    assert result.quality.total == 11
    assert result.quality.valid == 0
    assert result.quality.status is QualityStatus.UNUSABLE
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()


@pytest.mark.parametrize(
    "timestamp,field",
    [
        ("04.12.2026, 13:30", "unverified"),
        ("", "missing"),
        ("invalid", "invalid"),
    ],
)
def test_temporal_mapping(timestamp, field):

    result = process(payload([
        station_row(timestamp=timestamp),
    ]))

    assert result.temporal.total == 11
    assert result.temporal.verified == 0
    assert getattr(result.temporal, field) == 11


def test_mixed_temporal_mapping():

    row = station_row()

    row[8] = ""
    row[10] = "invalid"

    result = process(payload([row]))

    assert result.temporal.missing == 1
    assert result.temporal.invalid == 1
    assert result.temporal.unverified == 9
    assert result.temporal.verified == 0


def test_numeric_temporal_independence():

    result = process(payload([
        station_row(timestamp="invalid"),
    ]))

    assert result.quality.valid == 11
    assert result.quality.status is QualityStatus.CLEAN

    assert result.temporal.invalid == 11
    assert result.temporal.verified == 0

    assert result.normalized_observations == ()
    assert result.historical_candidates == ()


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [station_row()],
        [station_row(raw="NE")],
        [station_row(raw="invalid")],
        [station_row(raw="-3,35")],
        [station_row(timestamp="")],
        [station_row(timestamp="invalid")],
        [station_row("TEST1"), station_row("TEST2")],
    ],
)
def test_native_pipeline_parity(rows):

    data = payload(rows)

    native = process_vienna_payload(data)
    result = process(data)

    for name in (
        "total",
        "valid",
        "missing",
        "invalid",
        "quarantined",
    ):
        assert getattr(
            result.quality,
            name,
        ) == getattr(native.quality, name)

    for name in (
        "unverified",
        "missing",
        "invalid",
    ):
        assert getattr(
            result.temporal,
            name,
        ) == getattr(
            native.quality,
            f"temporal_{name}",
        )

    assert result.temporal.verified == 0
    assert result.quality.status.value == native.quality.status

    if native.quality.total:
        assert result.quality.valid_ratio == native.quality.valid_ratio
    else:
        assert result.quality.valid_ratio is None
        assert native.quality.valid_ratio == 0.0


def test_operational_permissions_closed():

    result = process(payload([station_row()]))

    for name in (
        "network_authorized",
        "live_alert_allowed",
        "persistence_allowed",
        "redistribution_allowed",
        "historical_use_authorized",
    ):
        assert getattr(result.restrictions, name) is False

    assert result.provenance.remote_origin_verified is False
    assert result.provenance.license_verified is False


def test_deterministic_processing():

    data = payload([station_row()])

    assert process(data) == process(data)


def test_processing_policy_rechecked(monkeypatch):

    adapter = make_adapter()

    def deny(*args, **kwargs):
        raise LicensePolicyViolation("Test policy denial")

    def forbidden(*args, **kwargs):
        pytest.fail("Pipeline called after policy denial")

    monkeypatch.setattr(
        f"{MODULE}.validate_data_usage",
        deny,
    )

    monkeypatch.setattr(
        f"{MODULE}.process_vienna_payload",
        forbidden,
    )

    with pytest.raises(LicensePolicyViolation):

        adapter.process_payload(
            payload([station_row()]),
            request=make_request(),
        )


def test_capability_validation_required(monkeypatch):

    def deny(result):
        raise ValueError("Test capability denial")

    monkeypatch.setattr(
        f"{MODULE}.validate_result_capability",
        deny,
    )

    with pytest.raises(
        ValueError,
        match="Test capability denial",
    ):

        process(payload([station_row()]))


def test_attribution_validation_required(monkeypatch):

    def deny(*args, **kwargs):
        raise LicensePolicyViolation("Test attribution denial")

    def forbidden(*args, **kwargs):
        pytest.fail("Pipeline called after attribution denial")

    monkeypatch.setattr(
        f"{MODULE}.validate_attribution",
        deny,
    )

    monkeypatch.setattr(
        f"{MODULE}.process_vienna_payload",
        forbidden,
    )

    with pytest.raises(LicensePolicyViolation):

        process(payload([station_row()]))


def test_native_station_accounting_guard(monkeypatch):

    data = payload([station_row()])
    native = process_vienna_payload(data)

    modified = replace(native, station_count=2)

    monkeypatch.setattr(
        f"{MODULE}.process_vienna_payload",
        lambda data: modified,
    )

    with pytest.raises(
        ValueError,
        match="Native station accounting mismatch",
    ):
        process(data)


def test_native_numeric_accounting_guard(monkeypatch):

    data = payload([station_row()])
    native = process_vienna_payload(data)

    modified = replace(
        native,
        quality=replace(
            native.quality,
            valid=10,
            missing=1,
        ),
    )

    monkeypatch.setattr(
        f"{MODULE}.process_vienna_payload",
        lambda data: modified,
    )

    with pytest.raises(
        ValueError,
        match="Native numeric count mismatch",
    ):
        process(data)


def test_native_temporal_accounting_guard(monkeypatch):

    data = payload([station_row()])
    native = process_vienna_payload(data)

    modified = replace(
        native,
        quality=replace(
            native.quality,
            temporal_unverified=10,
            temporal_missing=1,
        ),
    )

    monkeypatch.setattr(
        f"{MODULE}.process_vienna_payload",
        lambda data: modified,
    )

    with pytest.raises(
        ValueError,
        match="Native temporal count mismatch",
    ):
        process(data)


@pytest.mark.parametrize(
    "field",
    [
        "eligible_for_historical_analysis",
        "eligible_for_live_alert",
    ],
)
def test_native_promotion_guard(monkeypatch, field):

    data = payload([station_row()])
    native = process_vienna_payload(data)

    first = replace(
        native.measurements[0],
        **{field: True},
    )

    modified = replace(
        native,
        measurements=(
            first,
            *native.measurements[1:],
        ),
    )

    monkeypatch.setattr(
        f"{MODULE}.process_vienna_payload",
        lambda data: modified,
    )

    with pytest.raises(
        ValueError,
        match="promotion blocked",
    ):
        process(data)


def test_native_measurement_time_guard(monkeypatch):

    data = payload([station_row()])
    native = process_vienna_payload(data)

    first = native.measurements[0]

    modified_first = replace(
        first,
        temporal=replace(
            first.temporal,
            measured_at=NOW,
        ),
    )

    modified = replace(
        native,
        measurements=(
            modified_first,
            *native.measurements[1:],
        ),
    )

    monkeypatch.setattr(
        f"{MODULE}.process_vienna_payload",
        lambda data: modified,
    )

    with pytest.raises(
        ValueError,
        match="Measurement time promotion blocked",
    ):
        process(data)


def test_native_valid_ratio_guard(monkeypatch):

    data = payload([station_row()])
    native = process_vienna_payload(data)

    modified = replace(
        native,
        quality=replace(
            native.quality,
            valid_ratio=0.5,
        ),
    )

    monkeypatch.setattr(
        f"{MODULE}.process_vienna_payload",
        lambda data: modified,
    )

    with pytest.raises(
        ValueError,
        match="Native valid ratio mismatch",
    ):
        process(data)
