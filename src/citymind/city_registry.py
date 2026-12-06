"""Canonical city configuration registry.

Registry membership does not authorize city activation,
network access or operational data usage.
"""

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType

from citymind.ingestion.provider_interface import ProviderId
from citymind.ingestion.provider_capability import (
    ProviderCapability,
    get_provider_capability,
)
from citymind.ingestion.provider_calendar import (
    get_provider_timezone,
)
from citymind.ingestion.provider_license import (
    ProviderLicensePolicy,
    get_provider_license_policy,
)


class CityRole(str, Enum):
    CORE = "core"
    OPTIONAL = "optional"


@dataclass(frozen=True, slots=True)
class CityConfig:

    provider_id: ProviderId
    display_name: str
    role: CityRole

    def __post_init__(self) -> None:

        if type(self.provider_id) is not ProviderId:
            raise TypeError("Invalid provider identity")

        if type(self.role) is not CityRole:
            raise TypeError("Invalid city role")

        if (
            type(self.display_name) is not str
            or not self.display_name.strip()
        ):
            raise ValueError("Invalid city display name")

        expected_role = (
            CityRole.CORE
            if self.provider_id is ProviderId.IZMIR
            else CityRole.OPTIONAL
        )

        if self.role is not expected_role:
            raise ValueError("City role mismatch")

    @property
    def capability(self) -> ProviderCapability:
        return get_provider_capability(self.provider_id)

    @property
    def city_id(self) -> str:
        return self.capability.city_id

    @property
    def country_code(self) -> str:
        return self.capability.country_code

    @property
    def timezone(self) -> str:
        return get_provider_timezone(
            self.provider_id.value
        ).key

    @property
    def license_policy(self) -> ProviderLicensePolicy:
        return get_provider_license_policy(
            self.provider_id
        )

    @property
    def is_core(self) -> bool:
        return self.role is CityRole.CORE

    @property
    def supports_offline_processing(self) -> bool:
        return self.capability.supports_offline_processing

    @property
    def activation_required(self) -> bool:
        return self.role is CityRole.OPTIONAL

    @property
    def live_activation_allowed(self) -> bool:
        return False

    @property
    def automatic_activation_allowed(self) -> bool:
        return False

    @property
    def network_authorized(self) -> bool:
        return False

    @property
    def persistence_allowed(self) -> bool:
        return False

    @property
    def redistribution_allowed(self) -> bool:
        return False

    @property
    def historical_use_authorized(self) -> bool:
        return False

    @property
    def live_alert_allowed(self) -> bool:
        return False


_CONFIGS = (
    CityConfig(
        ProviderId.IZMIR,
        "Izmir",
        CityRole.CORE,
    ),
    CityConfig(
        ProviderId.VIENNA,
        "Vienna",
        CityRole.OPTIONAL,
    ),
    CityConfig(
        ProviderId.BARCELONA,
        "Barcelona",
        CityRole.OPTIONAL,
    ),
)

_CITY_REGISTRY = MappingProxyType({
    config.city_id: config
    for config in _CONFIGS
})

_PROVIDER_REGISTRY = MappingProxyType({
    config.provider_id: config
    for config in _CONFIGS
})


def get_city_config(city_id: str) -> CityConfig:

    if type(city_id) is not str:
        raise TypeError("Invalid city identity")

    if city_id not in _CITY_REGISTRY:
        raise ValueError("Unknown city")

    return _CITY_REGISTRY[city_id]


def get_city_by_provider(
    provider_id: ProviderId,
) -> CityConfig:

    if type(provider_id) is not ProviderId:
        raise TypeError("Invalid provider identity")

    return _PROVIDER_REGISTRY[provider_id]


def list_city_configs() -> tuple[CityConfig, ...]:
    return tuple(_CITY_REGISTRY.values())


def get_core_city() -> CityConfig:
    return get_city_by_provider(ProviderId.IZMIR)


def list_optional_cities() -> tuple[CityConfig, ...]:
    return tuple(
        config
        for config in list_city_configs()
        if config.role is CityRole.OPTIONAL
    )
