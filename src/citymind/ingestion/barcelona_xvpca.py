"""Conservative Barcelona XVPCA provider adapter."""

from datetime import date

import httpx

from citymind.network.access import (
    require_provider_access,
)

from citymind.network.barcelona_query import (
    PROVIDER_ID,
    build_barcelona_url,
)

from citymind.network.client import SecureHTTPClient

from citymind.network.errors import URLPolicyViolation

from citymind.ingestion.barcelona_json_parser import (
    MAX_JSON_BYTES,
    BarcelonaJSONError,
)

from citymind.ingestion.barcelona_normalizer import (
    BarcelonaNormalizationError,
)

from citymind.ingestion.barcelona_temporal import (
    BarcelonaTemporalError,
)

from citymind.ingestion.barcelona_pipeline import (
    BarcelonaIngestionResult,
    process_barcelona_payload,
)


CITY_ID = "barcelona"
COUNTRY_CODE = "ES"

EXPECTED_MEDIA_TYPE = "application/json"


class BarcelonaProviderError(ValueError):
    """Sanitized provider validation error."""


class BarcelonaProviderAccessDenied(
    BarcelonaProviderError
):
    """Barcelona real-provider access is not approved."""


def _require_access() -> None:

    try:
        require_provider_access(PROVIDER_ID)

    except URLPolicyViolation:
        raise BarcelonaProviderAccessDenied(
            "Barcelona provider access is not approved"
        ) from None


def _validate_content_type(
    response: httpx.Response,
) -> None:

    values = response.headers.get_list(
        "Content-Type"
    )

    if len(values) != 1:
        raise BarcelonaProviderError(
            "Invalid provider content type"
        )

    parts = values[0].split(";")

    if parts[0].strip().lower() != EXPECTED_MEDIA_TYPE:
        raise BarcelonaProviderError(
            "Unexpected provider media type"
        )

    if len(parts) > 2:
        raise BarcelonaProviderError(
            "Unsupported content type parameters"
        )

    if len(parts) == 2:

        name, separator, value = (
            parts[1].partition("=")
        )

        if (
            separator != "="
            or name.strip().lower() != "charset"
            or value.strip().lower()
            not in ("utf-8", '"utf-8"')
        ):
            raise BarcelonaProviderError(
                "Unsupported provider charset"
            )


def _extract_json_payload(
    response: httpx.Response,
) -> bytes:

    if type(response) is not httpx.Response:
        raise BarcelonaProviderError(
            "Invalid provider response"
        )

    if response.status_code != 200:
        raise BarcelonaProviderError(
            "Unexpected provider status"
        )

    _validate_content_type(response)

    encoding = response.headers.get(
        "Content-Encoding", "identity"
    ).strip().lower()

    if encoding != "identity":
        raise BarcelonaProviderError(
            "Unsupported response encoding"
        )

    try:
        payload = response.content

    except httpx.ResponseNotRead:
        raise BarcelonaProviderError(
            "Provider response is not buffered"
        ) from None

    if (
        type(payload) is not bytes
        or not payload
        or len(payload) > MAX_JSON_BYTES
    ):
        raise BarcelonaProviderError(
            "Invalid provider payload size or type"
        )

    lengths = response.headers.get_list(
        "Content-Length"
    )

    if len(lengths) > 1:
        raise BarcelonaProviderError(
            "Ambiguous response length"
        )

    if lengths:

        length = lengths[0]

        if (
            not length.isascii()
            or not length.isdecimal()
            or len(length) > 20
            or int(length) != len(payload)
        ):
            raise BarcelonaProviderError(
                "Invalid response length"
            )

    return payload


def process_barcelona_response(
    response: httpx.Response,
    requested_date: date,
) -> BarcelonaIngestionResult:
    """Validate and close a buffered provider response."""

    if type(response) is not httpx.Response:
        raise BarcelonaProviderError(
            "Invalid provider response"
        )

    try:

        if type(requested_date) is not date:
            raise BarcelonaProviderError(
                "Invalid requested date"
            )

        payload = _extract_json_payload(response)

        try:
            return process_barcelona_payload(
                payload,
                requested_date,
            )

        except (
            BarcelonaJSONError,
            BarcelonaNormalizationError,
            BarcelonaTemporalError,
        ):
            raise BarcelonaProviderError(
                "Invalid provider measurement payload"
            ) from None

    finally:
        response.close()


def _fetch_barcelona_once(
    requested_date: date,
) -> BarcelonaIngestionResult:
    """Bounded transport path protected by provider policy."""

    _require_access()

    if type(requested_date) is not date:
        raise BarcelonaProviderError(
            "Invalid requested date"
        )

    url = build_barcelona_url(
        requested_date
    )

    with SecureHTTPClient(
        PROVIDER_ID,
        timeout=20.0,
    ) as client:

        response = client.get(url)

        return process_barcelona_response(
            response,
            requested_date,
        )


def ingest_barcelona_observations(
    requested_date: date,
) -> BarcelonaIngestionResult:
    """Keep public ingestion blocked pending verification."""

    raise BarcelonaProviderAccessDenied(
        "Barcelona provider access is not approved"
    )
