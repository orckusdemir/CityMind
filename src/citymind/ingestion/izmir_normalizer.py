"""Provider-specific normalization for Izmir Municipality."""

import math
import re

from types import MappingProxyType
from typing import Literal

from citymind.ingestion.izmir_municipality import (
    IzmirDataError,
)


Pollutant = Literal["pm10", "so2"]

QualityStatus = Literal[
    "valid",
    "missing",
    "invalid",
    "quarantined",
]


POLLUTANT_MAPPING = MappingProxyType({
    1: "pm10",
    2: "so2",
})

POLLUTANT_NAMES = MappingProxyType({
    "PM10": "pm10",
    "SO2": "so2",
    "SO₂": "so2",
})

MAX_NUMERIC_LENGTH = 64

NUMERIC_PATTERN = re.compile(
    r"[+-]?[0-9]+(?:\.[0-9]+)?",
    flags=re.ASCII,
)


def normalize_pollutant(
    gas_id: object,
    gas_name: object,
) -> Pollutant:
    """Validate both provider pollutant identifiers."""

    if type(gas_id) is not int:
        raise IzmirDataError(
            "Invalid pollutant identifier"
        )

    if type(gas_name) is not str:
        raise IzmirDataError(
            "Invalid pollutant name"
        )

    if len(gas_name) > 32:
        raise IzmirDataError(
            "Pollutant name limit exceeded"
        )

    expected = POLLUTANT_MAPPING.get(gas_id)

    actual = POLLUTANT_NAMES.get(
        gas_name.strip().upper()
    )

    if expected is None or actual is None:
        raise IzmirDataError(
            "Unsupported pollutant"
        )

    if expected != actual:
        raise IzmirDataError(
            "Pollutant identifier mismatch"
        )

    return expected


def normalize_value(
    raw_value: object,
) -> tuple[float | None, QualityStatus]:
    """Normalize a concentration without inventing data."""

    if raw_value is None:
        return None, "missing"

    if type(raw_value) is str:

        if len(raw_value) > MAX_NUMERIC_LENGTH:
            return None, "invalid"

        cleaned = raw_value.strip()

        if not cleaned:
            return None, "missing"

        if NUMERIC_PATTERN.fullmatch(cleaned) is None:
            return None, "invalid"

        try:
            value = float(cleaned)
        except (ValueError, OverflowError):
            return None, "invalid"

    elif type(raw_value) in (int, float):

        try:
            value = float(raw_value)
        except (ValueError, OverflowError):
            return None, "invalid"

    else:
        return None, "invalid"

    if not math.isfinite(value):
        return None, "invalid"

    if value < 0:
        return None, "quarantined"

    if value == 0:
        value = 0.0

    return value, "valid"


from datetime import date, datetime, timezone
import unicodedata

from citymind.ingestion.izmir_municipality import (
    build_source_url,
    validate_payload,
    PROVIDER_ID,
    CITY_ID,
    COUNTRY_CODE,
)

from citymind.ingestion.observation_schema import (
    NormalizedAirQualityObservation,
)


OBSERVATION_DATE_PATTERN = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2})T00:00:00",
    flags=re.ASCII,
)


def normalize_observation_date(
    raw_date: object,
) -> date:
    """Preserve the source date without inventing UTC time."""

    if type(raw_date) is not str:
        raise IzmirDataError(
            "Invalid observation date type"
        )

    match = OBSERVATION_DATE_PATTERN.fullmatch(
        raw_date
    )

    if match is None:
        raise IzmirDataError(
            "Unsupported observation date format"
        )

    try:
        return date.fromisoformat(match.group(1))

    except ValueError:
        raise IzmirDataError(
            "Invalid observation calendar date"
        ) from None


def normalize_region(
    region_id: object,
    region_name: object,
) -> tuple[str, str]:
    """Preserve provider region identity."""

    if (
        type(region_id) is not int
        or not 1 <= region_id <= 2147483647
    ):
        raise IzmirDataError(
            "Invalid region identifier"
        )

    if type(region_name) is not str:
        raise IzmirDataError(
            "Invalid region name"
        )

    if not 1 <= len(region_name) <= 200:
        raise IzmirDataError(
            "Region name length violation"
        )

    if any(
        unicodedata.category(char).startswith("C")
        for char in region_name
    ):
        raise IzmirDataError(
            "Invalid region name characters"
        )

    name = region_name.strip()

    if not name:
        raise IzmirDataError(
            "Empty region name"
        )

    return str(region_id), name


def normalize_observation(
    record: dict,
    *,
    requested_date: date,
    retrieved_at: datetime,
) -> NormalizedAirQualityObservation:
    """Convert one provider record to the shared contract."""

    source_url = build_source_url(requested_date)

    validate_payload([record])

    if (
        type(retrieved_at) is not datetime
        or retrieved_at.tzinfo is None
        or retrieved_at.utcoffset() is None
    ):
        raise IzmirDataError(
            "Retrieval timestamp must be timezone-aware"
        )

    observation_date = normalize_observation_date(
        record["OlcumTarihi"]
    )

    if observation_date > requested_date:
        raise IzmirDataError(
            "Observation date exceeds requested date"
        )

    region_id, region_name = normalize_region(
        record["BolgeId"],
        record["BolgeAdi"],
    )

    pollutant = normalize_pollutant(
        record["GazId"],
        record["GazAdi"],
    )

    value, quality_status = normalize_value(
        record["OlcumDegeri"]
    )

    return NormalizedAirQualityObservation(
        city_id=CITY_ID,
        country_code=COUNTRY_CODE,
        provider_id=PROVIDER_ID,
        source_type="physical_measurement",
        region_id=region_id,
        region_name=region_name,
        station_id=None,
        pollutant=pollutant,
        value=value,
        unit="µg/m³",
        observation_date=observation_date,
        requested_date=requested_date,
        measured_at=None,
        retrieved_at=retrieved_at.astimezone(
            timezone.utc
        ),
        averaging_period="daily",
        quality_status=quality_status,
        source_url=source_url,
        eligible_for_live_alert=False,
    )
