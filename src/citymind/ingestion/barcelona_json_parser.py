"""Strict Barcelona XVPCA JSON parsing and hourly expansion."""

import json
import math
import re
import unicodedata

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from citymind.network.barcelona_query import (
    MAX_RECORDS,
    MUNICIPALITY_CODE,
)


MAX_JSON_BYTES = 256 * 1024
MAX_FIELD_LENGTH = 256

HOURLY_FIELDS = tuple(
    f"h{hour:02d}"
    for hour in range(1, 25)
)

REQUIRED_FIELDS = frozenset({
    "codi_ine",
    "codi_eoi",
    "nom_estacio",
    "data",
    "contaminant",
    "magnitud",
    "unitats",
})

IDENTIFIER_PATTERN = re.compile(
    r"[A-Za-z0-9_-]{1,64}",
    flags=re.ASCII,
)

SOURCE_DATE_PATTERN = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2})"
    r"T00:00:00\.000",
    flags=re.ASCII,
)


class BarcelonaJSONError(ValueError):
    """Sanitized Barcelona JSON validation error."""


@dataclass(frozen=True, slots=True)
class BarcelonaRawMeasurement:

    municipality_code: str
    station_candidate: str
    station_name: str

    source_date: date
    source_date_text: str

    pollutant_label: str
    magnitude_code: str
    source_unit: str

    hour_field: str
    hour_index: int

    raw_value: str | int | float | None
    field_present: bool


@dataclass(frozen=True, slots=True)
class BarcelonaParsedJSON:

    requested_date: date
    record_count: int
    station_count: int

    measurements: tuple[BarcelonaRawMeasurement, ...]

    @property
    def possible_truncation(self) -> bool:
        return self.record_count == MAX_RECORDS


def reject_duplicate_keys(pairs):

    result = {}

    for key, value in pairs:

        if key in result:
            raise BarcelonaJSONError(
                "Duplicate JSON object key"
            )

        result[key] = value

    return result


def reject_nonfinite_constant(value):

    raise BarcelonaJSONError(
        "Nonfinite JSON constant"
    )


def parse_safe_float(token: str) -> float:
    """Reject unsafe JSON floating-point conversions."""

    if len(token) > 128:
        raise BarcelonaJSONError(
            "JSON numeric token limit exceeded"
        )

    try:
        exact = Decimal(token)
        value = float(exact)

    except (
        InvalidOperation,
        ValueError,
        OverflowError,
    ):
        raise BarcelonaJSONError(
            "Invalid JSON numeric conversion"
        ) from None

    if not exact.is_finite() or not math.isfinite(value):
        raise BarcelonaJSONError(
            "JSON numeric overflow"
        )

    if value == 0.0 and exact != 0:
        raise BarcelonaJSONError(
            "JSON numeric underflow"
        )

    return value

def parse_safe_int(token: str) -> int:
    """Enforce bounded integer conversion."""

    if len(token) > 79:
        raise BarcelonaJSONError(
            "JSON integer token limit exceeded"
        )

    value = int(token)

    if value.bit_length() > 256:
        raise BarcelonaJSONError(
            "JSON integer limit exceeded"
        )

    return value

def validate_text(value):

    if (
        type(value) is not str
        or not 1 <= len(value) <= MAX_FIELD_LENGTH
        or not value.strip()
    ):
        raise BarcelonaJSONError(
            "Invalid record text field"
        )

    if any(
        unicodedata.category(character).startswith("C")
        for character in value
    ):
        raise BarcelonaJSONError(
            "Invalid record text character"
        )

    return value


def validate_identifier(value):

    value = validate_text(value)

    if not IDENTIFIER_PATTERN.fullmatch(value):
        raise BarcelonaJSONError(
            "Invalid record identifier"
        )

    return value


def validate_source_date(value, requested_date):

    value = validate_text(value)

    match = SOURCE_DATE_PATTERN.fullmatch(value)

    if match is None:
        raise BarcelonaJSONError(
            "Invalid source date format"
        )

    try:

        actual_date = date.fromisoformat(
            match.group(1)
        )

    except ValueError:

        raise BarcelonaJSONError(
            "Invalid source calendar date"
        ) from None

    if actual_date != requested_date:
        raise BarcelonaJSONError(
            "Source date does not match request"
        )

    return actual_date


def validate_raw_value(value):

    if value is None:
        return None

    if type(value) is str:

        if len(value) > MAX_FIELD_LENGTH:
            raise BarcelonaJSONError(
                "Measurement field limit exceeded"
            )

        if any(
            unicodedata.category(character).startswith("C")
            for character in value
        ):
            raise BarcelonaJSONError(
                "Invalid measurement character"
            )

        return value

    if type(value) is int:

        if value.bit_length() > 256:
            raise BarcelonaJSONError(
                "Measurement integer limit exceeded"
            )

        return value

    if type(value) is float:

        if not math.isfinite(value):
            raise BarcelonaJSONError(
                "Nonfinite measurement"
            )

        return value

    raise BarcelonaJSONError(
        "Invalid measurement value type"
    )


def parse_barcelona_json(
    payload: bytes,
    requested_date: date,
) -> BarcelonaParsedJSON:
    """Decode bounded JSON and preserve all 24 hourly fields."""

    if type(requested_date) is not date:
        raise BarcelonaJSONError(
            "Invalid requested date"
        )

    if (
        type(payload) is not bytes
        or not payload
        or len(payload) > MAX_JSON_BYTES
    ):
        raise BarcelonaJSONError(
            "Invalid JSON payload size or type"
        )

    try:

        text = payload.decode(
            "utf-8",
            errors="strict",
        )

        records = json.loads(
            text,
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_nonfinite_constant,
            parse_float=parse_safe_float,
            parse_int=parse_safe_int,
        )

    except (ValueError, RecursionError):

        raise BarcelonaJSONError(
            "Invalid JSON payload"
        ) from None

    if type(records) is not list:
        raise BarcelonaJSONError(
            "Expected JSON array"
        )

    if len(records) > MAX_RECORDS:
        raise BarcelonaJSONError(
            "Record limit exceeded"
        )

    measurements = []
    stations = set()
    record_keys = set()
    station_names = {}
    pollutant_codes = {}
    magnitude_labels = {}

    for record in records:

        if type(record) is not dict:
            raise BarcelonaJSONError(
                "Invalid record object"
            )

        if not REQUIRED_FIELDS.issubset(record):
            raise BarcelonaJSONError(
                "Required record fields missing"
            )

        for field in record:

            if (
                re.fullmatch(
                    r"[hH][0-9]+",
                    field,
                    flags=re.ASCII,
                )
                and field not in HOURLY_FIELDS
            ):
                raise BarcelonaJSONError(
                    "Unexpected hourly field"
                )

        if record["codi_ine"] != MUNICIPALITY_CODE:
            raise BarcelonaJSONError(
                "Unexpected municipality"
            )

        station = validate_identifier(
            record["codi_eoi"]
        )

        station_name = validate_text(
            record["nom_estacio"]
        )

        pollutant = validate_text(
            record["contaminant"]
        )

        magnitude = validate_identifier(
            record["magnitud"]
        )

        unit = validate_text(
            record["unitats"]
        )

        actual_date = validate_source_date(
            record["data"],
            requested_date,
        )

        previous_name = station_names.setdefault(
            station,
            station_name,
        )

        if previous_name != station_name:
            raise BarcelonaJSONError(
                "Conflicting station identity"
            )

        logical_pollutant = (
            "PM25"
            if pollutant == "PM2.5"
            else pollutant
        )

        previous_code = pollutant_codes.setdefault(
            logical_pollutant,
            magnitude,
        )

        if previous_code != magnitude:
            raise BarcelonaJSONError(
                "Conflicting pollutant magnitude code"
            )

        previous_label = magnitude_labels.setdefault(
            magnitude,
            logical_pollutant,
        )

        if previous_label != logical_pollutant:
            raise BarcelonaJSONError(
                "Conflicting magnitude pollutant label"
            )

        key = (
            station,
            logical_pollutant,
            actual_date,
        )

        if key in record_keys:
            raise BarcelonaJSONError(
                "Duplicate source record"
            )

        record_keys.add(key)
        stations.add(station)

        for hour, field in enumerate(
            HOURLY_FIELDS,
            start=1,
        ):

            measurements.append(
                BarcelonaRawMeasurement(
                    municipality_code=MUNICIPALITY_CODE,
                    station_candidate=station,
                    station_name=station_name,
                    source_date=actual_date,
                    source_date_text=record["data"],
                    pollutant_label=pollutant,
                    magnitude_code=magnitude,
                    source_unit=unit,
                    hour_field=field,
                    hour_index=hour,
                    raw_value=validate_raw_value(
                        record.get(field)
                    ),
                    field_present=field in record,
                )
            )

    return BarcelonaParsedJSON(
        requested_date=requested_date,
        record_count=len(records),
        station_count=len(stations),
        measurements=tuple(measurements),
    )
