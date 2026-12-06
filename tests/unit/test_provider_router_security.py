"""Adversarial offline tests for the provider router."""

from dataclasses import replace
from datetime import date, timedelta
from types import MappingProxyType

import pytest

import citymind.ingestion.provider_router as router_module

from citymind.ingestion.provider_router import (
    ProviderRoutingError,
)

from citymind.ingestion.provider_interface import (
    ProviderId,
    SourceType,
)

from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
    LicensePolicyViolation,
)

from citymind.ingestion.provider_result import (
    ProviderTemporalSummary,
    QualityUnit,
)

from citymind.ingestion.izmir_municipality import (
    IzmirDataError,
)

from citymind.ingestion.vienna_csv_parser import (
    ViennaCSVError,
)

from citymind.ingestion.barcelona_json_parser import (
    BarcelonaJSONError,
)

from test_provider_router import (
    make_router,
    make_request,
    PAYLOADS,
)


PROVIDERS = tuple(ProviderId)


def valid_result(provider):

    return make_router().process_payload(
        PAYLOADS[provider](),
        request=make_request(provider),
    )


def install_adapter(
    monkeypatch,
    provider,
    *,
    result=None,
    error=None,
    identity=None,
    source=SourceType.PHYSICAL_MEASUREMENT,
):

    calls = []

    class TestAdapter:

        provider_id = (
            provider if identity is None else identity
        )

        source_type = source

        def __init__(self, *, origin, purpose):

            calls.append("init")

            assert origin is DataOrigin.SYNTHETIC_FIXTURE
            assert purpose is DataUsagePurpose.OFFLINE_TEST

        def process_payload(self, payload, *, request):

            calls.append("process")

            if error is not None:
                raise error

            return result

    mapping = dict(router_module._ADAPTER_TYPES)
    mapping[provider] = TestAdapter

    monkeypatch.setattr(
        router_module,
        "_ADAPTER_TYPES",
        MappingProxyType(mapping),
    )

    return calls


def route(provider):

    return make_router().process_payload(
        PAYLOADS[provider](),
        request=make_request(provider),
    )


def test_adapter_mapping_immutable():

    with pytest.raises(TypeError):

        router_module._ADAPTER_TYPES[
            ProviderId.IZMIR
        ] = object


def test_adapter_mapping_complete():

    assert set(
        router_module._ADAPTER_TYPES
    ) == set(PROVIDERS)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_missing_adapter_fails_closed(monkeypatch, provider):

    mapping = dict(router_module._ADAPTER_TYPES)

    del mapping[provider]

    monkeypatch.setattr(
        router_module,
        "_ADAPTER_TYPES",
        MappingProxyType(mapping),
    )

    with pytest.raises(
        ProviderRoutingError,
        match="Provider adapter unavailable",
    ):
        route(provider)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_adapter_identity_mismatch(monkeypatch, provider):

    other = next(
        item for item in PROVIDERS
        if item is not provider
    )

    calls = install_adapter(
        monkeypatch,
        provider,
        identity=other,
    )

    with pytest.raises(
        ProviderRoutingError,
        match="Adapter provider mismatch",
    ):
        route(provider)

    assert calls == ["init"]


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize(
    "source",
    [SourceType.UNKNOWN, SourceType.MODEL_ESTIMATE],
)
def test_adapter_source_mismatch(
    monkeypatch,
    provider,
    source,
):

    calls = install_adapter(
        monkeypatch,
        provider,
        source=source,
    )

    with pytest.raises(
        ProviderRoutingError,
        match="Adapter source type mismatch",
    ):
        route(provider)

    assert calls == ["init"]


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize(
    "invalid_result",
    [None, {}, [], True, "invalid"],
)
def test_invalid_result_type(
    monkeypatch,
    provider,
    invalid_result,
):

    install_adapter(
        monkeypatch,
        provider,
        result=invalid_result,
    )

    with pytest.raises(
        TypeError,
        match="Invalid provider result",
    ):
        route(provider)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_cross_provider_result_rejected(
    monkeypatch,
    provider,
):

    other = next(
        item for item in PROVIDERS
        if item is not provider
    )

    result = valid_result(other)

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(
        ProviderRoutingError,
        match="Result provider mismatch",
    ):
        route(provider)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_result_request_mismatch(monkeypatch, provider):

    result = valid_result(provider)

    modified_request = replace(
        result.request,
        now=result.request.now + timedelta(minutes=1),
    )

    object.__setattr__(
        result,
        "request",
        modified_request,
    )

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(
        ProviderRoutingError,
        match="Result request mismatch",
    ):
        route(provider)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_invalid_restrictions_rejected(
    monkeypatch,
    provider,
):

    result = valid_result(provider)

    object.__setattr__(
        result,
        "restrictions",
        {},
    )

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(
        ProviderRoutingError,
        match="Invalid result restrictions",
    ):
        route(provider)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_quality_accounting_revalidated(
    monkeypatch,
    provider,
):

    result = valid_result(provider)

    object.__setattr__(
        result.quality,
        "total",
        result.quality.total + 1,
    )

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(
        ValueError,
        match="Quality accounting mismatch",
    ):
        route(provider)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_quality_boolean_counter_rejected(
    monkeypatch,
    provider,
):

    result = valid_result(provider)

    object.__setattr__(
        result.quality,
        "valid",
        True,
    )

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(ValueError):
        route(provider)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_city_identity_revalidated(
    monkeypatch,
    provider,
):

    result = valid_result(provider)

    object.__setattr__(
        result,
        "city_id",
        "unknown",
    )

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(
        ValueError,
        match="Provider city mismatch",
    ):
        route(provider)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_result_source_revalidated(
    monkeypatch,
    provider,
):

    result = valid_result(provider)

    object.__setattr__(
        result,
        "source_type",
        SourceType.MODEL_ESTIMATE,
    )

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(
        ValueError,
        match="Provider source type mismatch",
    ):
        route(provider)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_quality_unit_revalidated(
    monkeypatch,
    provider,
):

    result = valid_result(provider)

    wrong_unit = next(
        unit for unit in QualityUnit
        if unit is not result.quality.unit
    )

    object.__setattr__(
        result.quality,
        "unit",
        wrong_unit,
    )

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(ValueError):
        route(provider)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_verified_temporal_promotion_rejected(
    monkeypatch,
    provider,
):

    result = valid_result(provider)

    object.__setattr__(
        result,
        "temporal",
        ProviderTemporalSummary(
            total=result.quality.accepted,
            verified=result.quality.accepted,
        ),
    )

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(
        ValueError,
        match="Temporal verification unsupported",
    ):
        route(provider)


@pytest.mark.parametrize(
    "provider",
    [ProviderId.VIENNA, ProviderId.BARCELONA],
)
def test_temporal_summary_cannot_be_removed(
    monkeypatch,
    provider,
):

    result = valid_result(provider)

    object.__setattr__(
        result,
        "temporal",
        None,
    )

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(
        ValueError,
        match="Temporal summary required",
    ):
        route(provider)


def test_izmir_observation_coverage_revalidated(
    monkeypatch,
):

    provider = ProviderId.IZMIR

    result = valid_result(provider)

    object.__setattr__(
        result,
        "observations",
        (),
    )

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(
        ValueError,
        match="Incomplete observation coverage",
    ):
        route(provider)


def test_izmir_observation_request_revalidated(
    monkeypatch,
):

    provider = ProviderId.IZMIR

    result = valid_result(provider)

    observation = result.observations[0]

    modified_request = replace(
        observation.request,
        now=observation.request.now + timedelta(minutes=1),
    )

    object.__setattr__(
        observation,
        "request",
        modified_request,
    )

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(
        ProviderRoutingError,
        match="Observation request mismatch",
    ):
        route(provider)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_invalid_observation_container_rejected(
    monkeypatch,
    provider,
):

    result = valid_result(provider)

    object.__setattr__(
        result,
        "observations",
        list(result.observations),
    )

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(
        TypeError,
        match="Invalid result observations",
    ):
        route(provider)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_invalid_truncation_type_rejected(
    monkeypatch,
    provider,
):

    result = valid_result(provider)

    object.__setattr__(
        result,
        "possible_truncation",
        1,
    )

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(
        TypeError,
        match="Invalid truncation flag",
    ):
        route(provider)


@pytest.mark.parametrize(
    "provider",
    [ProviderId.IZMIR, ProviderId.VIENNA],
)
def test_unexpected_truncation_rejected(
    monkeypatch,
    provider,
):

    result = valid_result(provider)

    object.__setattr__(
        result,
        "possible_truncation",
        True,
    )

    install_adapter(
        monkeypatch,
        provider,
        result=result,
    )

    with pytest.raises(
        ValueError,
        match="Unexpected truncation flag",
    ):
        route(provider)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_policy_denial_before_dispatch(
    monkeypatch,
    provider,
):

    router = make_router()

    calls = install_adapter(
        monkeypatch,
        provider,
    )

    def deny(*args, **kwargs):
        raise LicensePolicyViolation("Test policy denial")

    monkeypatch.setattr(
        router_module,
        "validate_data_usage",
        deny,
    )

    with pytest.raises(LicensePolicyViolation):

        router.process_payload(
            PAYLOADS[provider](),
            request=make_request(provider),
        )

    assert calls == []


@pytest.mark.parametrize("provider", PROVIDERS)
def test_attribution_denial_before_dispatch(
    monkeypatch,
    provider,
):

    calls = install_adapter(
        monkeypatch,
        provider,
    )

    def deny(*args, **kwargs):
        raise LicensePolicyViolation("Test attribution denial")

    monkeypatch.setattr(
        router_module,
        "validate_attribution",
        deny,
    )

    with pytest.raises(LicensePolicyViolation):
        route(provider)

    assert calls == []


@pytest.mark.parametrize("provider", PROVIDERS)
def test_offline_capability_denial(
    monkeypatch,
    provider,
):

    calls = install_adapter(
        monkeypatch,
        provider,
    )

    class DisabledCapability:
        supports_offline_processing = False

    monkeypatch.setattr(
        router_module,
        "get_provider_capability",
        lambda provider_id: DisabledCapability(),
    )

    with pytest.raises(
        ProviderRoutingError,
        match="Offline processing unsupported",
    ):
        route(provider)

    assert calls == []


@pytest.mark.parametrize("provider", PROVIDERS)
def test_adapter_failure_never_falls_back(
    monkeypatch,
    provider,
):

    calls = []

    class FailingAdapter:

        provider_id = provider
        source_type = SourceType.PHYSICAL_MEASUREMENT

        def __init__(self, **kwargs):
            calls.append("selected")

        def process_payload(self, payload, *, request):
            calls.append("failed")
            raise RuntimeError("Native pipeline failure")

    class ForbiddenFallback:

        def __init__(self, **kwargs):
            pytest.fail("Unexpected provider fallback")

    mapping = {
        item: (
            FailingAdapter
            if item is provider
            else ForbiddenFallback
        )
        for item in PROVIDERS
    }

    monkeypatch.setattr(
        router_module,
        "_ADAPTER_TYPES",
        MappingProxyType(mapping),
    )

    with pytest.raises(
        RuntimeError,
        match="Native pipeline failure",
    ):
        route(provider)

    assert calls == ["selected", "failed"]


@pytest.mark.parametrize(
    "provider,payload,error",
    [
        (ProviderId.IZMIR, b"[]", IzmirDataError),
        (ProviderId.VIENNA, [], ViennaCSVError),
        (ProviderId.BARCELONA, [], BarcelonaJSONError),
        (ProviderId.VIENNA, b"[]", ViennaCSVError),
    ],
)
def test_native_payload_format_isolation(
    provider,
    payload,
    error,
):

    with pytest.raises(error):

        make_router().process_payload(
            payload,
            request=make_request(provider),
        )


@pytest.mark.parametrize("provider", PROVIDERS)
def test_tampered_provider_request_rejected(
    monkeypatch,
    provider,
):

    request = make_request(provider)

    object.__setattr__(
        request,
        "provider_id",
        provider.value,
    )

    calls = install_adapter(
        monkeypatch,
        provider,
    )

    with pytest.raises(TypeError):

        make_router().process_payload(
            None,
            request=request,
        )

    assert calls == []


@pytest.mark.parametrize("provider", PROVIDERS)
def test_result_reconstructed_after_validation(
    monkeypatch,
    provider,
):

    original = valid_result(provider)

    install_adapter(
        monkeypatch,
        provider,
        result=original,
    )

    result = route(provider)

    assert result == original
    assert result is not original
    assert result.quality is not original.quality

    if original.temporal is not None:
        assert result.temporal is not original.temporal

    for new, old in zip(
        result.observations,
        original.observations,
    ):
        assert new is not old
        assert new.observation is not old.observation
