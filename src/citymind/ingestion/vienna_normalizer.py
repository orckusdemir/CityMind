"""Conservative numeric normalization for Vienna measurements."""

import math
import re

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Literal

from citymind.ingestion.vienna_csv_parser import (
    POLLUTANT_COLUMNS,
    ViennaRawMeasurement,
)


MAX_NUMERIC_LENGTH = 64

DECIMAL_PATTERN = re.compile(
    r"-?[0-9]+(?:,[0-9]+)?",
    flags=re.ASCII,
)

MISSING_MARKERS = frozenset({
    "",
    "NE",
    "---",
})

ALLOWED_CONTRACTS = frozenset(
    (
        column.pollutant,
        column.source_period,
        column.source_unit,
    )
    for column in POLLUTANT_COLUMNS
)

QualityStatus = Literal[
    "valid",
    "missing",
    "invalid",
    "quarantined",
]


class ViennaNormalizationError(ValueError):
    """Sanitized normalization error."""


@dataclass(frozen=True, slots=True)
class ViennaNormalizedValue:

    source: ViennaRawMeasurement
    value: float | None
    unit: Literal["µg/m³"]
    quality_status: QualityStatus
    reason: str

    eligible_for_historical_analysis: Literal[False] = False
    eligible_for_live_alert: Literal[False] = False


def normalize_vienna_value(
    measurement: ViennaRawMeasurement,
) -> ViennaNormalizedValue:
    """Normalize concentration without resolving temporal identity."""

    if type(measurement) is not ViennaRawMeasurement:
        raise ViennaNormalizationError(
            "Expected Vienna raw measurement"
        )

    contract = (
        measurement.pollutant,
        measurement.source_period,
        measurement.source_unit,
    )

    if any(type(item) is not str for item in contract):
        raise ViennaNormalizationError(
            "Invalid measurement contract"
        )

    if contract not in ALLOWED_CONTRACTS:
        raise ViennaNormalizationError(
            "Unsupported pollutant-period-unit contract"
        )

    if type(measurement.raw_value) is not str:
        raise ViennaNormalizationError(
            "Invalid raw measurement type"
        )

    def result(
        value: float | None,
        status: QualityStatus,
        reason: str,
    ) -> ViennaNormalizedValue:

        return ViennaNormalizedValue(
            source=measurement,
            value=value,
            unit="µg/m³",
            quality_status=status,
            reason=reason,
        )

    if len(measurement.raw_value) > MAX_NUMERIC_LENGTH:
        return result(
            None,
            "invalid",
            "numeric_length_exceeded",
        )

    raw = measurement.raw_value.strip(" ")

    if raw in MISSING_MARKERS:
        return result(
            None,
            "missing",
            "source_missing_marker",
        )

    if not DECIMAL_PATTERN.fullmatch(raw):
        return result(
            None,
            "invalid",
            "invalid_numeric_format",
        )

    try:
        numeric = Decimal(raw.replace(",", "."))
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

    if measurement.source_unit == "mg/m³":
        # Convert exactly before the final float representation.
        # The numeric input length is bounded above.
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
