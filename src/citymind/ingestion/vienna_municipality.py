"""Conservative Vienna municipal CSV provider adapter."""

import httpx

from citymind.network.client import SecureHTTPClient
from citymind.network.access import require_provider_access
from citymind.network.errors import URLPolicyViolation

from citymind.ingestion.vienna_csv_parser import (
    MAX_CSV_BYTES,
    ViennaCSVError,
)

from citymind.ingestion.vienna_pipeline import (
    ViennaIngestionResult,
    process_vienna_payload,
)


PROVIDER_ID = "vienna_municipality"
CITY_ID = "vienna"
COUNTRY_CODE = "AT"

SOURCE_URL = (
    "https://www.wien.gv.at"
    "/ma22-lgb/umweltgut/lumesakt-v2.csv"
)

EXPECTED_MEDIA_TYPE = "text/csv"


class ViennaProviderError(ValueError):
    """Sanitized Vienna provider validation error."""


class ViennaProviderAccessDenied(ViennaProviderError):
    """Provider access is not yet approved."""


def _extract_csv_payload(
    response: httpx.Response,
) -> bytes:
    """Validate a bounded HTTP response before CSV parsing."""

    if type(response) is not httpx.Response:
        raise ViennaProviderError(
            "Invalid provider response"
        )

    if response.status_code != 200:
        raise ViennaProviderError(
            "Unexpected provider status"
        )

    media_type = response.headers.get(
        "Content-Type", ""
    ).split(";", 1)[0].strip().lower()

    if media_type != EXPECTED_MEDIA_TYPE:
        raise ViennaProviderError(
            "Unexpected provider media type"
        )

    encoding = response.headers.get(
        "Content-Encoding", "identity"
    ).strip().lower()

    if encoding != "identity":
        raise ViennaProviderError(
            "Unsupported response encoding"
        )

    try:
        payload = response.content
    except httpx.ResponseNotRead:
        raise ViennaProviderError(
            "Provider response is not buffered"
        ) from None

    if type(payload) is not bytes:
        raise ViennaProviderError(
            "Invalid response content type"
        )

    if not payload or len(payload) > MAX_CSV_BYTES:
        raise ViennaProviderError(
            "Invalid provider payload size"
        )

    return payload


def process_vienna_response(
    response: httpx.Response,
) -> ViennaIngestionResult:
    """Process and close a buffered provider response."""

    if type(response) is not httpx.Response:
        raise ViennaProviderError(
            "Invalid provider response"
        )

    try:
        payload = _extract_csv_payload(response)

        try:
            return process_vienna_payload(payload)
        except ViennaCSVError:
            raise ViennaProviderError(
                "Invalid provider CSV payload"
            ) from None

    finally:
        response.close()


def _fetch_vienna_once() -> ViennaIngestionResult:
    """Internal transport path for isolated mock verification."""

    try:
        require_provider_access(PROVIDER_ID)
    except URLPolicyViolation:
        raise ViennaProviderAccessDenied(
            "Vienna provider access is not approved"
        ) from None

    with SecureHTTPClient(
        PROVIDER_ID,
        timeout=20.0,
    ) as client:

        response = client.get(SOURCE_URL)

        return process_vienna_response(response)


def ingest_vienna_observations() -> ViennaIngestionResult:
    """Keep public real-data ingestion blocked pending review."""

    raise ViennaProviderAccessDenied(
        "Vienna provider access is not approved"
    )
