"""Normalize environmental evidence from local ingestion records."""

import hashlib
import json
import math
from datetime import datetime, timezone

from citymind.ingestion.schemas import WeatherMeasurement
from citymind.investigation.state import EvidenceRecord


def parse_utc(value, *, allow_naive=False):
    if not isinstance(value, str):
        raise ValueError("Invalid evidence timestamp")

    timestamp = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if timestamp.tzinfo is None:
        if not allow_naive:
            raise ValueError("Missing timezone")

        timestamp = timestamp.replace(
            tzinfo=timezone.utc
        )

    return timestamp.astimezone(timezone.utc)


def validate_number(value, minimum, maximum):
    if type(value) not in (int, float):
        raise ValueError("Invalid evidence number")

    if not math.isfinite(value):
        raise ValueError("Non-finite evidence number")

    if not minimum <= value <= maximum:
        raise ValueError("Evidence number out of range")

    return float(value)


def make_record(
    source,
    kind,
    observed_at,
    payload,
):
    content = {
        "source": source,
        "kind": kind,
        "observed_at": observed_at.isoformat(),
        "payload": payload,
    }

    encoded = json.dumps(
        content,
        sort_keys=True,
        allow_nan=False,
    ).encode("utf-8")

    return {
        "evidence_id": hashlib.sha256(encoded).hexdigest(),
        **content,
    }


def normalize_weather(
    record: dict,
    reference_time: datetime,
) -> EvidenceRecord | None:

    if (
        record.get("source") != "Open-Meteo"
        or record.get("data_type") != "modeled_weather"
        or record.get("location") != "Izmir, Turkiye"
    ):
        return None

    data = record["validated_data"]

    for field in (
        "temperature_2m",
        "relative_humidity_2m",
        "wind_speed_10m",
    ):
        if type(data[field]) not in (int, float):
            return None

    weather = WeatherMeasurement.model_validate(data)

    observed_at = parse_utc(
        data["time"],
        allow_naive=True,
    )

    retrieved_at = parse_utc(record["retrieved_at"])

    if observed_at > retrieved_at:
        return None

    if retrieved_at > datetime.now(timezone.utc):
        return None

    difference = abs(
        (reference_time - observed_at).total_seconds()
    )

    if difference > 3600:
        return None

    payload = {
        "location": "Izmir, Turkiye",
        "temperature_c": validate_number(
            weather.temperature_2m, -100, 70
        ),
        "humidity_percent": validate_number(
            weather.relative_humidity_2m, 0, 100
        ),
        "wind_speed_kmh": validate_number(
            weather.wind_speed_10m, 0, 500
        ),
    }

    return make_record(
        "Open-Meteo",
        "modeled_weather",
        observed_at,
        payload,
    )


def normalize_pm25_history(
    record: dict,
    reference_time: datetime,
) -> list[EvidenceRecord]:

    if (
        record.get("source") != "OpenAQ"
        or record.get("data_type")
        != "historical_station_measurements"
        or record.get("pollutant") != "pm25"
        or record.get("unit") != "µg/m³"
        or record.get("station_id") != 2946
        or record.get("sensor_id") != 2078778
    ):
        return []

    retrieved_at = parse_utc(record["retrieved_at"])

    if retrieved_at > datetime.now(timezone.utc):
        return []

    measurements = record["data"]["results"]

    if not isinstance(measurements, list):
        return []

    results = []

    for measurement in measurements[:100]:
        try:
            observed_at = parse_utc(
                measurement["period"]["datetimeTo"]["utc"]
            )

            age = (
                reference_time - observed_at
            ).total_seconds()

            if not 0 < age <= 86400:
                continue

            if observed_at > retrieved_at:
                continue

            value = validate_number(
                measurement["value"],
                0,
                10000,
            )

            results.append(
                make_record(
                    "OpenAQ",
                    "historical_measurements",
                    observed_at,
                    {
                        "station_id": 2946,
                        "sensor_id": 2078778,
                        "pollutant": "pm25",
                        "unit": "µg/m³",
                        "value": value,
                    },
                )
            )

        except (
            KeyError,
            TypeError,
            ValueError,
            OverflowError,
        ):
            continue

    return results
