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


def reject_duplicate_json_keys(
    pairs: list[tuple[str, object]],
) -> dict[str, object]:
    """Reject ambiguous JSON objects."""

    result = {}

    for key, value in pairs:
        if key in result:
            raise IzmirDataError(
                "Duplicate JSON object key"
            )

        result[key] = value

    return result


def _fetch_payload(
    observation_date: date,
) -> list[object]:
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
                payload = response.json(
                    object_pairs_hook=reject_duplicate_json_keys,
                )

            except (ValueError, RecursionError):
                raise IzmirDataError(
                    "Invalid JSON response"
                ) from None

            return validate_payload_envelope(payload)

        finally:
            response.close()


def validate_payload_envelope(
    payload: object,
) -> list:
    """Validate batch boundaries without rejecting individual records."""

    if type(payload) is not list:
        raise IzmirDataError(
            "Expected a JSON array"
        )

    if len(payload) > MAX_RECORDS:
        raise IzmirDataError(
            "Response record limit exceeded"
        )

    return payload



def fetch_observations(
    observation_date: date,
) -> list[dict]:
    """Fetch observations using strict record validation."""

    return validate_payload(
        _fetch_payload(observation_date)
    )


def fetch_observation_batch(
    observation_date: date,
) -> list:
    """Fetch a bounded batch for record-level normalization."""

    return _fetch_payload(observation_date)
