"""Offline tests for the common provider interface."""

from dataclasses import FrozenInstanceError
from datetime import date, datetime, timedelta, timezone

import pytest

from citymind.ingestion.provider_interface import (
    ProviderAdapter,
    ProviderId,
    ProviderRequest,
    SourceType,
)


NOW = datetime(
    2026, 12, 6, 12, 0,
    tzinfo=timezone.utc,
)


def make_request(**overrides):

    values = {
        "provider_id": ProviderId.IZMIR,
        "retrieved_at": NOW,
        "now": NOW,
        "requested_date": date(2026, 12, 6),
    }

    values.update(overrides)

    return ProviderRequest(**values)


@pytest.mark.parametrize(
    "provider",
    list(ProviderId),
)
def test_supported_provider_identity(provider):

    request = make_request(provider_id=provider)

    assert request.provider_id is provider


def test_provider_identity_values():

    assert ProviderId.IZMIR.value == "izmir_municipality"
    assert ProviderId.VIENNA.value == "vienna_municipality"
    assert ProviderId.BARCELONA.value == "catalonia_xvpca"


@pytest.mark.parametrize(
    "provider",
    [
        "izmir_municipality",
        "unknown",
        "",
        None,
        True,
        123,
    ],
)
def test_invalid_provider_identity(provider):

    with pytest.raises(TypeError):
        make_request(provider_id=provider)


def test_source_classification():

    assert SourceType.PHYSICAL_MEASUREMENT.value == (
        "physical_measurement"
    )

    assert SourceType.MODEL_ESTIMATE.value == (
        "model_estimate"
    )

    assert SourceType.UNKNOWN.value == "unknown"


def test_physical_and_model_sources_are_distinct():

    assert (
        SourceType.PHYSICAL_MEASUREMENT
        != SourceType.MODEL_ESTIMATE
    )


def test_request_is_immutable():

    request = make_request()

    with pytest.raises(FrozenInstanceError):
        request.provider_id = ProviderId.VIENNA


@pytest.mark.parametrize(
    "field",
    ["retrieved_at", "now"],
)
@pytest.mark.parametrize(
    "value",
    [
        None,
        "2026-12-06",
        datetime(2026, 12, 6, 12, 0),
        date(2026, 12, 6),
        True,
    ],
)
def test_invalid_timestamps(field, value):

    with pytest.raises(ValueError):
        make_request(**{field: value})


def test_future_retrieval_rejected():

    with pytest.raises(ValueError):
        make_request(
            retrieved_at=NOW + timedelta(seconds=1)
        )


def test_timezone_normalization():

    local_timezone = timezone(timedelta(hours=3))

    local_time = datetime(
        2026, 12, 6, 15, 0,
        tzinfo=local_timezone,
    )

    request = make_request(
        retrieved_at=local_time,
        now=local_time,
    )

    assert request.retrieved_at == NOW
    assert request.now == NOW

    assert request.retrieved_at.tzinfo is timezone.utc
    assert request.now.tzinfo is timezone.utc


@pytest.mark.parametrize(
    "value",
    [
        "2026-12-06",
        NOW,
        True,
        123,
    ],
)
def test_invalid_requested_date(value):

    with pytest.raises(TypeError):
        make_request(requested_date=value)


def test_future_requested_date_rejected():

    with pytest.raises(ValueError):
        make_request(
            requested_date=date(2026, 12, 7)
        )


def test_optional_requested_date():

    request = make_request(requested_date=None)

    assert request.requested_date is None


def test_historical_requested_date():

    request = make_request(
        requested_date=date(2026, 12, 3)
    )

    assert request.requested_date == date(2026, 12, 3)


class SyntheticAdapter:

    @property
    def provider_id(self) -> ProviderId:
        return ProviderId.IZMIR

    @property
    def source_type(self) -> SourceType:
        return SourceType.PHYSICAL_MEASUREMENT

    def process_payload(
        self,
        payload: object,
        *,
        request: ProviderRequest,
    ) -> tuple:

        if request.provider_id is not self.provider_id:
            raise ValueError("Provider mismatch")

        return (
            self.provider_id,
            self.source_type,
            payload,
        )


def test_structural_adapter_contract():

    adapter: ProviderAdapter[tuple] = SyntheticAdapter()

    result = adapter.process_payload(
        {"synthetic": True},
        request=make_request(),
    )

    assert result == (
        ProviderId.IZMIR,
        SourceType.PHYSICAL_MEASUREMENT,
        {"synthetic": True},
    )


def test_synthetic_adapter_rejects_provider_mismatch():

    adapter = SyntheticAdapter()

    with pytest.raises(ValueError):
        adapter.process_payload(
            {},
            request=make_request(
                provider_id=ProviderId.VIENNA
            ),
        )


def test_contract_does_not_expose_network_methods():

    assert not hasattr(ProviderAdapter, "fetch")
    assert not hasattr(ProviderAdapter, "activate")
    assert not hasattr(ProviderAdapter, "persist")
    assert not hasattr(ProviderAdapter, "publish")
