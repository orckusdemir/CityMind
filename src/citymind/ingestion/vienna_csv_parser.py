"""Strict parser for the observed Vienna Lumes v2.10 format."""

import csv
import io
import re
import unicodedata

from dataclasses import dataclass
from datetime import datetime


MAX_CSV_BYTES = 256 * 1024
MAX_STATION_ROWS = 1000
MAX_FIELD_LENGTH = 256
COLUMN_COUNT = 26

FORMAT_NAME = "Lumes"
FORMAT_VERSION = "v2.10"

EXPECTED_COLUMNS = tuple(
    ";Zeit-LTM;LTM;Zeit-Wind;WG;WR;Zeit-RF;RF;"
    "Zeit-NO2;NO2;Zeit-NOX;NOX;"
    "Zeit-PM10;PM10;PM10;"
    "Zeit-PM25;PM25;PM25;"
    "Zeit-O3;O3;O3;Zeit-SO2;SO2;"
    "Zeit-CO;CO;CO".split(";")
)

EXPECTED_PERIODS = tuple(
    ";;HMW;;HMW;HMW;;HMW;;HMW;;HMW;"
    ";MW24;HMW;;MW24;HMW;"
    ";1MW;HMW;;HMW;;MW8;HMW".split(";")
)

EXPECTED_UNITS = tuple(
    ";MESZ;°C;MESZ;km/h;°;MESZ;%;"
    "MESZ;µg/m³;MESZ;µg/m³;"
    "MESZ;µg/m³;µg/m³;"
    "MESZ;µg/m³;µg/m³;"
    "MESZ;µg/m³;µg/m³;"
    "MESZ;µg/m³;MESZ;mg/m³;mg/m³".split(";")
)

STATION_PATTERN = re.compile(
    r"[A-Za-z0-9_-]{1,32}",
    flags=re.ASCII,
)

FILE_TIMESTAMP_PATTERN = re.compile(
    r"[0-9]{2}\.[0-9]{2}\.[0-9]{2}-"
    r"[0-9]{2}:[0-9]{2}:[0-9]{2}",
    flags=re.ASCII,
)


class ViennaCSVError(ValueError):
    """Sanitized Vienna CSV validation error."""


@dataclass(frozen=True, slots=True)
class PollutantColumn:

    pollutant: str
    timestamp_index: int
    value_index: int
    source_period: str
    source_unit: str


POLLUTANT_COLUMNS = (
    PollutantColumn("no2", 8, 9, "HMW", "µg/m³"),
    PollutantColumn("nox", 10, 11, "HMW", "µg/m³"),
    PollutantColumn("pm10", 12, 13, "MW24", "µg/m³"),
    PollutantColumn("pm10", 12, 14, "HMW", "µg/m³"),
    PollutantColumn("pm25", 15, 16, "MW24", "µg/m³"),
    PollutantColumn("pm25", 15, 17, "HMW", "µg/m³"),
    PollutantColumn("o3", 18, 19, "1MW", "µg/m³"),
    PollutantColumn("o3", 18, 20, "HMW", "µg/m³"),
    PollutantColumn("so2", 21, 22, "HMW", "µg/m³"),
    PollutantColumn("co", 23, 24, "MW8", "mg/m³"),
    PollutantColumn("co", 23, 25, "HMW", "mg/m³"),
)


@dataclass(frozen=True, slots=True)
class ViennaRawMeasurement:

    station_candidate: str
    pollutant: str
    source_period: str
    source_unit: str
    source_timezone: str
    raw_timestamp: str
    raw_value: str


@dataclass(frozen=True, slots=True)
class ViennaParsedCSV:

    format_version: str
    raw_file_timestamp: str
    station_count: int
    measurements: tuple[ViennaRawMeasurement, ...]


def validate_fields(row: list[str]) -> None:

    for field in row:
        if len(field) > MAX_FIELD_LENGTH:
            raise ViennaCSVError("CSV field limit exceeded")

        if any(
            unicodedata.category(character).startswith("C")
            for character in field
        ):
            raise ViennaCSVError("Invalid CSV field character")


def validate_metadata(row: list[str]) -> str:

    if len(row) < 3 or len(row) > COLUMN_COUNT:
        raise ViennaCSVError("Invalid metadata row")

    if any(row[3:]):
        raise ViennaCSVError("Unexpected metadata fields")

    if row[0] != FORMAT_NAME:
        raise ViennaCSVError("Unsupported CSV format")

    if row[1] != FORMAT_VERSION:
        raise ViennaCSVError("Unsupported CSV version")

    timestamp = row[2]

    if not FILE_TIMESTAMP_PATTERN.fullmatch(timestamp):
        raise ViennaCSVError("Invalid file timestamp")

    try:
        datetime.strptime(timestamp, "%d.%m.%y-%H:%M:%S")
    except ValueError:
        raise ViennaCSVError(
            "Invalid file timestamp"
        ) from None

    return timestamp


def parse_vienna_csv(payload: bytes) -> ViennaParsedCSV:
    """Parse bounded CSV without interpreting measurement time."""

    if type(payload) is not bytes:
        raise ViennaCSVError("Expected CSV bytes")

    if not payload or len(payload) > MAX_CSV_BYTES:
        raise ViennaCSVError("Invalid CSV payload size")

    try:
        text = payload.decode("cp1252", errors="strict")
    except UnicodeDecodeError:
        raise ViennaCSVError("Invalid CSV encoding") from None

    for character in text:
        if character in ("\r", "\n"):
            continue

        if unicodedata.category(character).startswith("C"):
            raise ViennaCSVError("Invalid CSV character")

    try:
        reader = csv.reader(
            io.StringIO(text, newline=""),
            delimiter=";",
            strict=True,
        )

        headers = []

        for _ in range(4):
            row = next(reader, None)

            if row is None:
                raise ViennaCSVError("Incomplete CSV header")

            validate_fields(row)
            headers.append(row)

        metadata, columns, periods, units = headers

        raw_file_timestamp = validate_metadata(metadata)

        if tuple(columns) != EXPECTED_COLUMNS:
            raise ViennaCSVError("Unexpected CSV columns")

        if tuple(periods) != EXPECTED_PERIODS:
            raise ViennaCSVError("Unexpected averaging periods")

        if tuple(units) != EXPECTED_UNITS:
            raise ViennaCSVError("Unexpected CSV units")

        measurements = []
        stations = set()

        for row in reader:

            if len(stations) >= MAX_STATION_ROWS:
                raise ViennaCSVError("CSV station limit exceeded")

            if len(row) != COLUMN_COUNT:
                raise ViennaCSVError("Invalid CSV row width")

            validate_fields(row)

            station = row[0]

            if not STATION_PATTERN.fullmatch(station):
                raise ViennaCSVError("Invalid station candidate")

            if station in stations:
                raise ViennaCSVError("Duplicate station candidate")

            stations.add(station)

            for column in POLLUTANT_COLUMNS:

                measurements.append(
                    ViennaRawMeasurement(
                        station_candidate=station,
                        pollutant=column.pollutant,
                        source_period=column.source_period,
                        source_unit=column.source_unit,
                        source_timezone=units[
                            column.timestamp_index
                        ],
                        raw_timestamp=row[
                            column.timestamp_index
                        ],
                        raw_value=row[
                            column.value_index
                        ],
                    )
                )

    except csv.Error:
        raise ViennaCSVError("Malformed CSV payload") from None

    return ViennaParsedCSV(
        format_version=FORMAT_VERSION,
        raw_file_timestamp=raw_file_timestamp,
        station_count=len(stations),
        measurements=tuple(measurements),
    )
