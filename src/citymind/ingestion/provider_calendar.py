"""Provider-local calendar date calculations.

Calendar dates do not establish measurement timestamps,
source freshness or operational authorization.
"""

from datetime import date, datetime
from types import MappingProxyType
from zoneinfo import ZoneInfo


_PROVIDER_TIMEZONES = MappingProxyType({
    "izmir_municipality": "Europe/Istanbul",
    "vienna_municipality": "Europe/Vienna",
    "catalonia_xvpca": "Europe/Madrid",
})


def get_provider_timezone(
    provider_id: str,
) -> ZoneInfo:

    if type(provider_id) is not str:
        raise TypeError("Invalid provider identity")

    if provider_id not in _PROVIDER_TIMEZONES:
        raise ValueError("Unknown provider timezone")

    return ZoneInfo(
        _PROVIDER_TIMEZONES[provider_id]
    )


def provider_local_date(
    provider_id: str,
    timestamp: datetime,
) -> date:

    if (
        type(timestamp) is not datetime
        or timestamp.tzinfo is None
        or timestamp.utcoffset() is None
    ):
        raise ValueError(
            "Timestamp must be timezone-aware"
        )

    timezone = get_provider_timezone(provider_id)

    return timestamp.astimezone(timezone).date()
