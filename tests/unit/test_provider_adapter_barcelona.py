"""Offline Barcelona adapter integration and security tests."""

import json

from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime, timezone

import pytest

from citymind.ingestion.provider_adapters.barcelona import (
    BarcelonaAdapter,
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

from citymind.ingestion.barcelona_json_parser import (
    BarcelonaJSONError,
    HOURLY_FIELDS,
)

from citymind.ingestion.barcelona_pipeline import (
    process_barcelona_payload,
)


NOW = datetime(
    2026, 12, 6, 12,
    tzinfo=timezone.utc,
)

DAY = date(2026, 12, 3)

MODULE = "citymind.ingestion.provider_adapters.barcelona"


def record(station="TEST01", raw="12.5"):

    result = {
        "codi_ine": "08019",
        "codi_eoi": station,
        "nom_estacio": "Synthetic Station",
        "data": "2026-12-03T00:00:00.000",
        "contaminant": "NO2",
        "magnitud": "8",
        "unitats": "\u00b5g/m\u00b3",
    }

    result.update({
        field: raw
        for field in HOURLY_FIELDS
    })

    return result


def payload(records):

    return json.dumps(
        records,
        ensure_ascii=False,
    ).encode("utf-8")


def make_request(**changes):

    return ProviderRequest(
        **{
            "provider_id": ProviderId.BARCELONA,
            "requested_date": DAY,
            "retrieved_at": NOW,
            "now": NOW,
            **changes,
        }
    )


def make_adapter():

    return BarcelonaAdapter(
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

    assert adapter.provider_id is ProviderId.BARCELONA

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
        BarcelonaAdapter()


@pytest.mark.parametrize(
    "origin",
    [DataOrigin.REAL_PROVIDER, DataOrigin.UNKNOWN],
)
def test_unapproved_origin_blocked(origin):

    with pytest.raises(LicensePolicyViolation):

        BarcelonaAdapter(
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

        BarcelonaAdapter(
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose=purpose,
        )


@pytest.mark.parametrize(
    "origin",
    [None, True, "synthetic_fixture", 1],
)
def test_invalid_origin_type(origin):

    with pytest.raises(TypeError):

        BarcelonaAdapter(
            origin=origin,
            purpose=DataUsagePurpose.OFFLINE_TEST,
        )


@pytest.mark.parametrize(
    "purpose",
    [None, True, "offline_test", 1],
)
def test_invalid_purpose_type(purpose):

    with pytest.raises(TypeError):

        BarcelonaAdapter(
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose=purpose,
        )


@pytest.mark.parametrize(
    "provider",
    [ProviderId.IZMIR, ProviderId.VIENNA],
)
def test_cross_provider_request_blocked(provider):

    with pytest.raises(
        ValueError,
        match="Provider request mismatch",
    ):
        process(
            payload([record()]),
            provider_id=provider,
        )


@pytest.mark.parametrize(
    "invalid_request",
    [None, {}, True, "invalid"],
)
def test_invalid_request_type(invalid_request):

    with pytest.raises(TypeError):

        make_adapter().process_payload(
            payload([record()]),
            request=invalid_request,
        )


def test_requested_date_required():

    with pytest.raises(
        ValueError,
        match="Barcelona requested date required",
    ):
        process(
            payload([record()]),
            requested_date=None,
        )


def test_future_requested_date_blocked():

    with pytest.raises(ValueError):

        process(
            payload([record()]),
            requested_date=date(2026, 12, 7),
        )


def test_source_date_mismatch_rejected():

    with pytest.raises(BarcelonaJSONError):

        process(
            payload([record()]),
            requested_date=date(2026, 12, 4),
        )


@pytest.mark.parametrize(
    "invalid_payload",
    [
        None,
        {},
        [],
        "invalid",
        bytearray(b"[]"),
        memoryview(b"[]"),
        True,
        1,
    ],
)
def test_invalid_payload_type(invalid_payload):

    with pytest.raises(BarcelonaJSONError):
        process(invalid_payload)


@pytest.mark.parametrize(
    "invalid_payload",
    [b"", b"invalid", b"{}", b"null", b"\x00"],
)
def test_malformed_json_rejected(invalid_payload):

    with pytest.raises(BarcelonaJSONError):
        process(invalid_payload)


def test_empty_payload():

    result = process(payload([]))

    assert type(result) is UnifiedProviderResult
    assert result.quality.total == 0
    assert result.quality.status is QualityStatus.EMPTY
    assert result.quality.valid_ratio is None
    assert result.temporal.total == 0
    assert result.temporal.verified == 0
    assert result.possible_truncation is False


def test_single_record_mapping():

    result = process(payload([record()]))

    assert type(result) is UnifiedProviderResult
    assert result.provider_id is ProviderId.BARCELONA
    assert result.city_id == "barcelona"

    assert result.quality.unit is QualityUnit.HOURLY_MEASUREMENT
    assert result.quality.total == 24
    assert result.quality.valid == 24
    assert result.quality.valid_ratio == 1.0
    assert result.quality.status is QualityStatus.CLEAN

    assert result.temporal.total == 24
    assert result.temporal.unverified == 24
    assert result.temporal.verified == 0

    assert result.observations == ()
    assert result.normalized_observations == ()
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()


def test_multiple_record_mapping():

    result = process(payload([
        record("TEST01"),
        record("TEST02"),
        record("TEST03"),
    ]))

    assert result.quality.total == 72
    assert result.quality.valid == 72
    assert result.temporal.unverified == 72


def test_missing_field_mapping():

    row = record()

    del row["h01"]
    row["h02"] = None
    row["h03"] = ""

    result = process(payload([row]))

    assert result.quality.total == 24
    assert result.quality.valid == 21
    assert result.quality.missing == 3
    assert result.quality.valid_ratio == 0.875
    assert result.quality.status is QualityStatus.DEGRADED


@pytest.mark.parametrize(
    "raw",
    [None, "", "invalid", "-3.5"],
)
def test_unusable_numeric_mapping(raw):

    result = process(payload([record(raw=raw)]))

    assert result.quality.total == 24
    assert result.quality.valid == 0
    assert result.quality.status is QualityStatus.UNUSABLE
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()


@pytest.mark.parametrize(
    "records",
    [
        [],
        [record()],
        [record(raw=None)],
        [record(raw="")],
        [record(raw="invalid")],
        [record(raw="-3.5")],
        [record("TEST01"), record("TEST02")],
    ],
)
def test_native_pipeline_parity(records):

    data = payload(records)

    native = process_barcelona_payload(data, DAY)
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

    assert result.temporal.verified == 0
    assert result.temporal.missing == 0

    assert (
        result.temporal.unverified
        == native.quality.temporal_unverified
    )

    assert (
        result.temporal.invalid
        == native.quality.temporal_invalid
    )

    assert result.quality.status.value == native.quality.status

    assert (
        result.possible_truncation
        is native.possible_truncation
    )

    if native.quality.total:
        assert result.quality.valid_ratio == native.quality.valid_ratio
    else:
        assert result.quality.valid_ratio is None


def test_operational_permissions_closed():

    result = process(payload([record()]))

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

    data = payload([record()])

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
        f"{MODULE}.process_barcelona_payload",
        forbidden,
    )

    with pytest.raises(LicensePolicyViolation):

        adapter.process_payload(
            payload([record()]),
            request=make_request(),
        )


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
        f"{MODULE}.process_barcelona_payload",
        forbidden,
    )

    with pytest.raises(LicensePolicyViolation):
        process(payload([record()]))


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
        process(payload([record()]))


def patch_native(monkeypatch, native):

    monkeypatch.setattr(
        f"{MODULE}.process_barcelona_payload",
        lambda *args: native,
    )


def test_native_hourly_accounting_guard(monkeypatch):

    data = payload([record()])
    native = process_barcelona_payload(data, DAY)

    patch_native(
        monkeypatch,
        replace(native, record_count=2),
    )

    with pytest.raises(
        ValueError,
        match="Native hourly accounting mismatch",
    ):
        process(data)


def test_native_station_accounting_guard(monkeypatch):

    data = payload([record()])
    native = process_barcelona_payload(data, DAY)

    patch_native(
        monkeypatch,
        replace(native, station_count=2),
    )

    with pytest.raises(
        ValueError,
        match="Invalid native station count",
    ):
        process(data)


def test_native_requested_date_guard(monkeypatch):

    data = payload([record()])
    native = process_barcelona_payload(data, DAY)

    patch_native(
        monkeypatch,
        replace(
            native,
            requested_date=date(2026, 12, 4),
        ),
    )

    with pytest.raises(
        ValueError,
        match="Native requested date mismatch",
    ):
        process(data)


def test_native_truncation_guard(monkeypatch):

    data = payload([record()])
    native = process_barcelona_payload(data, DAY)

    patch_native(
        monkeypatch,
        replace(native, possible_truncation=True),
    )

    with pytest.raises(
        ValueError,
        match="Native truncation mismatch",
    ):
        process(data)


def test_truncation_preserved(monkeypatch):

    data = payload([record()])

    monkeypatch.setattr(
        "citymind.ingestion.barcelona_json_parser.MAX_RECORDS",
        1,
    )

    monkeypatch.setattr(
        f"{MODULE}.MAX_RECORDS",
        1,
    )

    result = process(data)

    assert result.possible_truncation is True
    assert result.quality.total == 24
    assert result.live_alert_candidates == ()


def test_native_numeric_accounting_guard(monkeypatch):

    data = payload([record()])
    native = process_barcelona_payload(data, DAY)

    modified = replace(
        native,
        quality=replace(
            native.quality,
            valid=23,
            missing=1,
        ),
    )

    patch_native(monkeypatch, modified)

    with pytest.raises(
        ValueError,
        match="Native numeric count mismatch",
    ):
        process(data)


def test_native_temporal_accounting_guard(monkeypatch):

    data = payload([record()])
    native = process_barcelona_payload(data, DAY)

    modified = replace(
        native,
        quality=replace(
            native.quality,
            temporal_unverified=23,
            temporal_invalid=1,
        ),
    )

    patch_native(monkeypatch, modified)

    with pytest.raises(
        ValueError,
        match="Native temporal count mismatch",
    ):
        process(data)


def test_native_missing_accounting_guard(monkeypatch):

    row = record()
    del row["h01"]

    data = payload([row])
    native = process_barcelona_payload(data, DAY)

    modified = replace(
        native,
        quality=replace(
            native.quality,
            absent_hour_fields=0,
            explicit_null_fields=1,
        ),
    )

    patch_native(monkeypatch, modified)

    with pytest.raises(
        ValueError,
        match="Native missing field count mismatch",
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

    data = payload([record()])
    native = process_barcelona_payload(data, DAY)

    first = replace(
        native.measurements[0],
        **{field: True},
    )

    patch_native(
        monkeypatch,
        replace(
            native,
            measurements=(
                first,
                *native.measurements[1:],
            ),
        ),
    )

    with pytest.raises(
        ValueError,
        match="promotion blocked",
    ):
        process(data)


def test_native_measurement_time_guard(monkeypatch):

    data = payload([record()])
    native = process_barcelona_payload(data, DAY)

    first = native.measurements[0]

    modified_first = replace(
        first,
        temporal=replace(
            first.temporal,
            measured_at=NOW,
        ),
    )

    patch_native(
        monkeypatch,
        replace(
            native,
            measurements=(
                modified_first,
                *native.measurements[1:],
            ),
        ),
    )

    with pytest.raises(
        ValueError,
        match="Measurement time promotion blocked",
    ):
        process(data)


def test_native_valid_ratio_guard(monkeypatch):

    data = payload([record()])
    native = process_barcelona_payload(data, DAY)

    patch_native(
        monkeypatch,
        replace(
            native,
            quality=replace(
                native.quality,
                valid_ratio=0.5,
            ),
        ),
    )

    with pytest.raises(
        ValueError,
        match="Native valid ratio mismatch",
    ):
        process(data)
