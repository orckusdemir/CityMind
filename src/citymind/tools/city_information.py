"""Read-only multi-city technical information."""

from citymind.city_registry import get_city_config
from citymind.ingestion.pollutant_analysis import (
    supported_pollutants,
)


def get_city_information(city_id: str) -> dict:
    config = get_city_config(city_id)
    capability = config.capability

    return {
        "schema_version": 1,
        "city_id": config.city_id,
        "provider_id": config.provider_id.value,
        "country_code": config.country_code,
        "timezone": config.timezone,
        "role": config.role.value,
        "source_type": capability.source_type.value,
        "temporal_profile": capability.temporal_profile.value,
        "supported_pollutants": list(
            supported_pollutants(city_id)
        ),
        "activation_required": config.activation_required,
        "supports_offline_processing": True,
        "network_authorized": False,
        "license_verified": False,
        "live_alert_allowed": False,
        "persistence_allowed": False,
        "redistribution_allowed": False,
    }
