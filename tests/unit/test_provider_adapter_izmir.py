"""Offline Izmir adapter integration and security tests."""

from dataclasses import FrozenInstanceError
from datetime import date, datetime, timezone

import pytest

from citymind.ingestion.izmir_municipality import (
    IzmirDataError,
)

from citymind.ingestion.izmir_pipeline import (
    process_izmir_payload,
)

from citymind.ingestion.provider_adapters.izmir import (
    IzmirAdapter,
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


NOW = datetime(
    2026, 12, 6, 12,
    tzinfo=timezone.utc,
)

REQUESTED_DATE = date(2026, 12, 6)


def record(**changes):

    return {
        "OlcumTarihi": "2026-12-03T00:00:00",
        "BolgeId": 6,
        "BolgeAdi": "Synthetic Region",
        "OlcumDegeri": "11",
        "GazId": 1,
        "GazAdi": "PM10",
        **changes,
    }


def make_request(**changes):

    return ProviderRequest(
        **{
            "provider_id": ProviderId.IZMIR,
            "requested_date": REQUESTED_DATE,
            "retrieved_at": NOW,
            "now": NOW,
            **changes,
        }
    )


def make_adapter():

    return IzmirAdapter(
        origin=DataOrigin.SYNTHETIC_FIXTURE,
        purpose=DataUsagePurpose.OFFLINE_TEST,
    )


def process(payload, **changes):

    return make_adapter().process_payload(
        payload,
        request=make_request(**changes),
    )


def test_canonical_identity():

    adapter = make_adapter()

    assert adapter.provider_id is ProviderId.IZMIR

    assert (
        adapter.source_type
        is SourceType.PHYSICAL_MEASUREMENT
    )


def test_adapter_is_immutable():

    adapter = make_adapter()

    with pytest.raises(FrozenInstanceError):
        adapter.origin = DataOrigin.REAL_PROVIDER


def test_origin_and_purpose_required():

    with pytest.raises(TypeError):
        IzmirAdapter()


@pytest.mark.parametrize(
    "origin",
    [DataOrigin.REAL_PROVIDER, DataOrigin.UNKNOWN],
)
def test_unapproved_origin_blocked(origin):

    with pytest.raises(LicensePolicyViolation):

        IzmirAdapter(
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

        IzmirAdapter(
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose=purpose,
        )


@pytest.mark.parametrize(
    "origin",
    [None, True, "synthetic_fixture", 1],
)
def test_invalid_origin_type(origin):

    with pytest.raises(TypeError):

        IzmirAdapter(
            origin=origin,
            purpose=DataUsagePurpose.OFFLINE_TEST,
        )


@pytest.mark.parametrize(
    "purpose",
    [None, True, "offline_test", 1],
)
def test_invalid_purpose_type(purpose):

    with pytest.raises(TypeError):

        IzmirAdapter(
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose=purpose,
        )


@pytest.mark.parametrize(
    "provider",
    [ProviderId.VIENNA, ProviderId.BARCELONA],
)
def test_cross_provider_request_blocked(provider):

    with pytest.raises(
        ValueError,
        match="Provider request mismatch",
    ):

        process(
            [record()],
            provider_id=provider,
        )


@pytest.mark.parametrize(
    "invalid_request",
    [None, {}, True, "invalid"],
)
def test_invalid_request_type(invalid_request):

    with pytest.raises(TypeError):

        make_adapter().process_payload(
            [record()],
            request=invalid_request,
        )


def test_missing_requested_date():

    with pytest.raises(
        ValueError,
        match="Izmir requested date required",
    ):

        process(
            [record()],
            requested_date=None,
        )


@pytest.mark.parametrize(
    "payload",
    [None, {}, "invalid", (), [None] * 1001],
)
def test_invalid_payload_envelope(payload):

    with pytest.raises(IzmirDataError):
        process(payload)


def test_empty_payload():

    result = process([])

    assert type(result) is UnifiedProviderResult
    assert result.quality.total == 0
    assert result.quality.status is QualityStatus.EMPTY
    assert result.quality.valid_ratio is None
    assert result.observations == ()
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()


def test_valid_observation_mapping():

    result = process([record()])

    assert type(result) is UnifiedProviderResult
    assert result.provider_id is ProviderId.IZMIR
    assert result.city_id == "izmir"
    assert result.quality.unit is QualityUnit.RECORD
    assert result.quality.status is QualityStatus.CLEAN
    assert result.quality.total == 1
    assert result.quality.valid == 1
    assert result.quality.accepted == 1
    assert result.observation_coverage_complete

    item = result.observations[0]

    assert item.observation.value == 11.0
    assert item.observation.pollutant == "pm10"
    assert item.observation_id.startswith("obs-v1-")
    assert item.reporting_delay_days == 3
    assert item.freshness.status == "unknown"
    assert item.freshness.age_seconds is None

    assert len(result.historical_candidates) == 1
    assert result.live_alert_candidates == ()


def test_rejected_record_accounting():

    result = process([
        record(),
        None,
        {},
        record(GazId=99),
    ])

    assert result.quality.total == 4
    assert result.quality.valid == 1
    assert result.quality.rejected == 3
    assert result.quality.accepted == 1
    assert result.quality.status is QualityStatus.DEGRADED


def test_duplicate_accounting():

    result = process([
        record(),
        record(),
    ])

    assert result.quality.total == 2
    assert result.quality.duplicates == 1
    assert result.quality.accepted == 1
    assert len(result.observations) == 1


def test_conflict_accounting():

    result = process([
        record(),
        record(OlcumDegeri="25"),
    ])

    assert result.quality.total == 2
    assert result.quality.conflicts == 2
    assert result.quality.accepted == 0
    assert result.quality.status is QualityStatus.UNUSABLE
    assert result.observations == ()
    assert result.historical_candidates == ()


@pytest.mark.parametrize(
    "raw",
    [None, "NaN", "-3.35"],
)
def test_nonvalid_measurement_excluded(raw):

    result = process([
        record(OlcumDegeri=raw),
    ])

    assert result.quality.valid == 0
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()


@pytest.mark.parametrize(
    "payload",
    [
        [],
        [record()],
        [record(), None, {}],
        [record(), record()],
        [record(), record(OlcumDegeri="25")],
        [record(OlcumDegeri=None)],
    ],
)
def test_native_pipeline_parity(payload):

    native = process_izmir_payload(
        payload,
        requested_date=REQUESTED_DATE,
        retrieved_at=NOW,
        now=NOW,
    )

    result = process(payload)

    assert result.quality.total == native.quality.total_records
    assert result.quality.accepted == native.quality.accepted_count
    assert result.quality.valid == native.quality.valid_count
    assert result.quality.missing == native.quality.missing_count
    assert result.quality.invalid == native.quality.invalid_count
    assert result.quality.quarantined == native.quality.quarantined_count
    assert result.quality.rejected == native.quality.rejected_count
    assert result.quality.duplicates == native.quality.duplicate_count
    assert result.quality.conflicts == native.quality.conflict_count

    assert tuple(
        item.observation_id
        for item in result.observations
    ) == tuple(
        item.observation_id
        for item in native.assessed_observations
    )

    assert tuple(
        item.freshness
        for item in result.observations
    ) == tuple(
        item.freshness
        for item in native.assessed_observations
    )

    assert (
        result.historical_candidates
        == native.historical_candidates
    )


def test_operational_permissions_closed():

    result = process([record()])

    for name in (
        "network_authorized",
        "live_alert_allowed",
        "persistence_allowed",
        "redistribution_allowed",
        "historical_use_authorized",
    ):

        assert getattr(
            result.restrictions,
            name,
        ) is False

    assert result.provenance.remote_origin_verified is False
    assert result.provenance.license_verified is False


def test_deterministic_processing():

    payload = [record()]

    assert process(payload) == process(payload)


def test_local_calendar_boundary():

    now = datetime(
        2026, 12, 6, 22, 30,
        tzinfo=timezone.utc,
    )

    result = process(
        [
            record(
                OlcumTarihi="2026-12-07T00:00:00"
            )
        ],
        requested_date=date(2026, 12, 7),
        retrieved_at=now,
        now=now,
    )

    item = result.observations[0]

    assert item.reporting_delay_days == 0
    assert item.freshness.status == "unknown"
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()


def test_processing_policy_rechecked(monkeypatch):

    adapter = make_adapter()

    def deny(*args, **kwargs):
        raise LicensePolicyViolation("Test policy denial")

    def unexpected_pipeline(*args, **kwargs):
        pytest.fail("Pipeline called after policy denial")

    monkeypatch.setattr(
        "citymind.ingestion.provider_adapters.izmir.validate_data_usage",
        deny,
    )

    monkeypatch.setattr(
        "citymind.ingestion.provider_adapters.izmir.process_izmir_payload",
        unexpected_pipeline,
    )

    with pytest.raises(LicensePolicyViolation):

        adapter.process_payload(
            [record()],
            request=make_request(),
        )


def test_capability_validation_required(monkeypatch):

    def deny(result):
        raise ValueError("Test capability denial")

    monkeypatch.setattr(
        "citymind.ingestion.provider_adapters.izmir.validate_result_capability",
        deny,
    )

    with pytest.raises(
        ValueError,
        match="Test capability denial",
    ):

        process([record()])


def test_no_network_fetch(monkeypatch):

    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected network fetch")

    monkeypatch.setattr(
        "citymind.ingestion.izmir_pipeline.fetch_observation_batch",
        forbidden,
    )

    result = process([record()])

    assert result.quality.valid == 1
