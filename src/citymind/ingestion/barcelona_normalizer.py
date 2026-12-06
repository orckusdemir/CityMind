"""Conservative Barcelona numeric value normalization."""

import math
import re

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from types import MappingProxyType
from typing import Literal

from citymind.ingestion.barcelona_json_parser import (
    BarcelonaRawMeasurement,
)


MAX_NUMERIC_LENGTH = 64

DECIMAL_PATTERN = re.compile(
    r"-?[0-9]+(?:\.[0-9]+)?",
    flags=re.ASCII,
)

POLLUTANT_MAPPING = MappingProxyType({
    "PM2.5": "pm25",
    "PM25": "pm25",
    "PM10": "pm10",
    "NO2": "no2",
    "NO": "no",
    "NOX": "nox",
    "O3": "o3",
    "SO2": "so2",
    "CO": "co",
})

MICROGRAM_UNITS = frozenset({
    "µg/m³",
    "µg/m3",
    "ug/m3",
})

MILLIGRAM_UNITS = frozenset({
    "mg/m³",
    "mg/m3",
})

QualityStatus = Literal[
    "valid",
    "missing",
    "invalid",
    "quarantined",
]


class BarcelonaNormalizationError(ValueError):
    """Sanitized Barcelona normalization error."""


@dataclass(frozen=True, slots=True)
class BarcelonaNormalizedValue:

    source: BarcelonaRawMeasurement
    pollutant: str
    value: float | None
    unit: Literal["µg/m³"]

    quality_status: QualityStatus
    reason: str

    eligible_for_historical_analysis: Literal[False] = False
    eligible_for_live_alert: Literal[False] = False


def normalize_barcelona_value(
    measurement: BarcelonaRawMeasurement,
) -> BarcelonaNormalizedValue:

    if type(measurement) is not BarcelonaRawMeasurement:
        raise BarcelonaNormalizationError(
            "Expected Barcelona raw measurement"
        )

    if (
        type(measurement.pollutant_label) is not str
        or type(measurement.source_unit) is not str
    ):
        raise BarcelonaNormalizationError(
            "Invalid measurement contract"
        )

    pollutant = POLLUTANT_MAPPING.get(
        measurement.pollutant_label
    )

    if pollutant is None:
        raise BarcelonaNormalizationError(
            "Unsupported pollutant identifier"
        )

    source_unit = measurement.source_unit

    if source_unit in MICROGRAM_UNITS:
        conversion_required = False

    elif (
        pollutant == "co"
        and source_unit in MILLIGRAM_UNITS
    ):
        conversion_required = True

    else:
        raise BarcelonaNormalizationError(
            "Unsupported pollutant-unit contract"
        )

    if type(measurement.field_present) is not bool:
        raise BarcelonaNormalizationError(
            "Invalid field presence flag"
        )

    def result(
        value: float | None,
        status: QualityStatus,
        reason: str,
    ) -> BarcelonaNormalizedValue:

        return BarcelonaNormalizedValue(
            source=measurement,
            pollutant=pollutant,
            value=value,
            unit="µg/m³",
            quality_status=status,
            reason=reason,
        )

    raw = measurement.raw_value

    if not measurement.field_present:

        if raw is not None:
            raise BarcelonaNormalizationError(
                "Inconsistent missing field"
            )

        return result(
            None,
            "missing",
            "hour_field_absent",
        )

    if raw is None:
        return result(
            None,
            "missing",
            "explicit_null",
        )

    if type(raw) is str:

        if len(raw) > MAX_NUMERIC_LENGTH:
            return result(
                None,
                "invalid",
                "numeric_length_exceeded",
            )

        text = raw.strip(" ")

        if not text:
            return result(
                None,
                "missing",
                "blank_measurement",
            )

        if not DECIMAL_PATTERN.fullmatch(text):
            return result(
                None,
                "invalid",
                "invalid_numeric_format",
            )

    elif type(raw) is int:

        if raw.bit_length() > 256:
            return result(
                None,
                "invalid",
                "integer_limit_exceeded",
            )

        text = str(raw)

        if len(text) > MAX_NUMERIC_LENGTH:
            return result(
                None,
                "invalid",
                "numeric_length_exceeded",
            )

    elif type(raw) is float:

        if not math.isfinite(raw):
            return result(
                None,
                "invalid",
                "nonfinite_measurement",
            )

        text = str(raw)

    else:
        raise BarcelonaNormalizationError(
            "Invalid raw measurement type"
        )

    try:
        numeric = Decimal(text)

    except InvalidOperation:
        return result(
            None,
            "invalid",
            "invalid_decimal",
        )

    if not numeric.is_finite():
        return result(
            None,
            "invalid",
            "nonfinite_measurement",
        )

    if numeric < 0:
        return result(
            None,
            "quarantined",
            "negative_measurement",
        )

    if conversion_required:

        parts = numeric.as_tuple()

        numeric = Decimal((
            parts.sign,
            parts.digits,
            parts.exponent + 3,
        ))

    try:
        value = float(numeric)

    except (ValueError, OverflowError):
        return result(
            None,
            "invalid",
            "numeric_conversion_failed",
        )

    if not math.isfinite(value):
        return result(
            None,
            "invalid",
            "nonfinite_measurement",
        )

    if value == 0 and numeric != 0:
        return result(
            None,
            "invalid",
            "numeric_underflow",
        )

    if value == 0:
        value = 0.0

    return result(
        value,
        "valid",
        "numeric_value_normalized",
    )
