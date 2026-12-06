"""Central city registry integration and security tests."""

from dataclasses import FrozenInstanceError

import pytest

from citymind.city_registry import (
    CityConfig,
    CityRole,
    get_city_config,
    get_city_by_provider,
    list_city_configs,
    get_core_city,
    list_optional_cities,
)
from citymind.ingestion.provider_interface import ProviderId
from citymind.ingestion.provider_capability import (
    get_provider_capability,
)
from citymind.ingestion.provider_license import (
    get_provider_license_policy,
)


CASES = (
    (
        "izmir",
        ProviderId.IZMIR,
        "TR",
        "Europe/Istanbul",
        CityRole.CORE,
    ),
    (
        "vienna",
        ProviderId.VIENNA,
        "AT",
        "Europe/Vienna",
        CityRole.OPTIONAL,
    ),
    (
        "barcelona",
        ProviderId.BARCELONA,
        "ES",
        "Europe/Madrid",
        CityRole.OPTIONAL,
    ),
)


def test_registry_membership():
    assert tuple(
        config.city_id
        for config in list_city_configs()
    ) == ("izmir", "vienna", "barcelona")


@pytest.mark.parametrize(
    "city_id,provider,country,timezone,role",
    CASES,
)
def test_city_configuration(
    city_id, provider, country, timezone, role
):
    config = get_city_config(city_id)

    assert config.provider_id is provider
    assert config.country_code == country
    assert config.timezone == timezone
    assert config.role is role

    assert config.capability == get_provider_capability(
        provider
    )

    assert config.license_policy == (
        get_provider_license_policy(provider)
    )

    assert get_city_by_provider(provider) is config
    assert config.supports_offline_processing is True


def test_core_city():
    config = get_core_city()

    assert config.city_id == "izmir"
    assert config.is_core is True
    assert config.activation_required is False


def test_optional_cities():
    configs = list_optional_cities()

    assert tuple(
        config.city_id for config in configs
    ) == ("vienna", "barcelona")

    assert all(
        config.activation_required
        for config in configs
    )


@pytest.mark.parametrize(
    "provider",
    tuple(ProviderId),
)
def test_operational_permissions_blocked(provider):
    config = get_city_by_provider(provider)

    for name in (
        "live_activation_allowed",
        "automatic_activation_allowed",
        "network_authorized",
        "persistence_allowed",
        "redistribution_allowed",
        "historical_use_authorized",
        "live_alert_allowed",
    ):
        assert getattr(config, name) is False


@pytest.mark.parametrize(
    "city_id",
    [
        "",
        "IZMIR",
        "Izmir",
        " izmir",
        "izmir ",
        "istanbul",
        "unknown",
        "../izmir",
    ],
)
def test_unknown_city_rejected(city_id):
    with pytest.raises(ValueError):
        get_city_config(city_id)


@pytest.mark.parametrize(
    "value",
    [None, 1, True, [], {}, ProviderId.IZMIR],
)
def test_invalid_city_type(value):
    with pytest.raises(TypeError):
        get_city_config(value)


@pytest.mark.parametrize(
    "value",
    ["izmir_municipality", None, 1, True],
)
def test_invalid_provider_type(value):
    with pytest.raises(TypeError):
        get_city_by_provider(value)


@pytest.mark.parametrize(
    "provider",
    tuple(ProviderId),
)
def test_city_configuration_immutable(provider):
    config = get_city_by_provider(provider)

    with pytest.raises(FrozenInstanceError):
        config.role = CityRole.CORE


@pytest.mark.parametrize(
    "provider,role",
    [
        (ProviderId.IZMIR, CityRole.OPTIONAL),
        (ProviderId.VIENNA, CityRole.CORE),
        (ProviderId.BARCELONA, CityRole.CORE),
    ],
)
def test_invalid_city_role_rejected(provider, role):
    with pytest.raises(ValueError):
        CityConfig(provider, "Test", role)


def test_string_role_rejected():
    with pytest.raises(TypeError):
        CityConfig(
            ProviderId.IZMIR,
            "Izmir",
            "core",
        )


def test_string_provider_rejected():
    with pytest.raises(TypeError):
        CityConfig(
            "izmir_municipality",
            "Izmir",
            CityRole.CORE,
        )


@pytest.mark.parametrize(
    "name",
    ["", " ", None, 123],
)
def test_invalid_display_name_rejected(name):
    with pytest.raises(ValueError):
        CityConfig(
            ProviderId.IZMIR,
            name,
            CityRole.CORE,
        )
