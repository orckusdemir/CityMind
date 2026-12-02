"""Bounded local OpenAQ measurement reader."""

import json

from pathlib import Path

from citymind.api.schemas import StoredMeasurement


RAW_DIRECTORY = Path("data/raw")

MAX_FILES = 30
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_RECORDS_PER_FILE = 100


def list_measurements(
    limit: int = 20,
    directory: Path = RAW_DIRECTORY,
) -> list[StoredMeasurement]:

    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid measurement limit")

    if not directory.is_dir():
        return []

    files = sorted(
        directory.glob("openaq_pm25_*.json"),
        reverse=True,
    )[:MAX_FILES]

    records = {}

    for path in files:
        try:
            if path.is_symlink() or not path.is_file():
                continue

            with path.open("rb") as stream:
                content = stream.read(MAX_FILE_BYTES + 1)

            if len(content) > MAX_FILE_BYTES:
                continue

            document = json.loads(content)

            if not isinstance(document, dict):
                continue

            if (
                document.get("source") != "OpenAQ"
                or document.get("station_id") != 2946
                or document.get("sensor_id") != 2078778
                or document.get("pollutant") != "pm25"
                or document.get("unit") != "µg/m³"
            ):
                continue

            data = document.get("data")

            if not isinstance(data, dict):
                continue

            results = data.get("results")

            if not isinstance(results, list):
                continue

            for item in results[:MAX_RECORDS_PER_FILE]:
                try:
                    measurement = StoredMeasurement(
                        value=item["value"],
                        measured_at=item["period"][
                            "datetimeTo"
                        ]["utc"],
                    )

                    key = (
                        measurement.measured_at,
                        measurement.value,
                    )

                    records[key] = measurement

                except (KeyError, TypeError, ValueError):
                    continue

        except (OSError, ValueError, TypeError):
            continue

    return sorted(
        records.values(),
        key=lambda item: item.measured_at,
        reverse=True,
    )[:limit]
