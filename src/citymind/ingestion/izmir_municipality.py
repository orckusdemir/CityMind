"""Izmir Municipality air quality data adapter."""

from datetime import date

from citymind.network.client import SecureHTTPClient


PROVIDER_ID = "izmir_municipality"
CITY_ID = "izmir"
COUNTRY_CODE = "TR"

BASE_URL = (
    "https://openapi.izmir.bel.tr"
    "/api/ibb/cevre/havadegerleri/"
)

MAX_RECORDS = 1000

REQUIRED_FIELDS = frozenset({
    "OlcumTarihi",
    "BolgeId",
    "OlcumDegeri",
    "BolgeAdi",
    "GazId",
    "GazAdi",
})


class IzmirDataError(ValueError):
    """Invalid municipality data response."""


def build_source_url(observation_date: date) -> str:
    """Build a strictly date-based source URL."""

    if type(observation_date) is not date:
        raise IzmirDataError(
            "Observation date must be a date object"
        )

    return BASE_URL + observation_date.isoformat()


def validate_payload(payload: object) -> list[dict]:
    """Validate the provider response structure."""

    if type(payload) is not list:
        raise IzmirDataError(
            "Expected a JSON array"
        )

    if len(payload) > MAX_RECORDS:
        raise IzmirDataError(
            "Response record limit exceeded"
        )

    for record in payload:

        if type(record) is not dict:
            raise IzmirDataError(
                "Invalid observation record"
            )

        if not REQUIRED_FIELDS.issubset(record):
            raise IzmirDataError(
                "Required observation fields missing"
            )

    return payload


def fetch_observations(
    observation_date: date,
) -> list[dict]:
    """Fetch municipality observations without persistence."""

    url = build_source_url(observation_date)

    with SecureHTTPClient(
        PROVIDER_ID,
        timeout=20.0,
    ) as client:

        response = client.get(url)

        try:
            content_type = (
                response.headers
                .get("Content-Type", "")
                .split(";", 1)[0]
                .strip()
                .lower()
            )

            if content_type != "application/json":
                raise IzmirDataError(
                    "Unexpected response content type"
                )

            try:
                payload = response.json()

            except (ValueError, RecursionError):
                raise IzmirDataError(
                    "Invalid JSON response"
                ) from None

            return validate_payload(payload)

        finally:
            response.close()
