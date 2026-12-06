"""Offline Vienna provider adapter security tests."""

from unittest.mock import MagicMock, patch

import httpx
import pytest

from citymind.ingestion.vienna_csv_parser import (
    COLUMN_COUNT,
    EXPECTED_COLUMNS,
    EXPECTED_PERIODS,
    EXPECTED_UNITS,
    MAX_CSV_BYTES,
    POLLUTANT_COLUMNS,
)

from citymind.ingestion.vienna_municipality import (
    PROVIDER_ID,
    SOURCE_URL,
    ViennaProviderError,
    ViennaProviderAccessDenied,
    process_vienna_response,
    ingest_vienna_observations,
    _fetch_vienna_once,
)


def synthetic_csv():

    row = [""] * COLUMN_COUNT
    row[0] = "TEST"

    for column in POLLUTANT_COLUMNS:
        row[column.timestamp_index] = (
            "04.12.2026, 13:30"
        )
        row[column.value_index] = "12,5"

    lines = [
        "Lumes;v2.10;04.12.26-13:30:00",
        ";".join(EXPECTED_COLUMNS),
        ";".join(EXPECTED_PERIODS),
        ";".join(EXPECTED_UNITS),
        ";".join(row),
    ]

    return ("\n".join(lines) + "\n").encode(
        "cp1252"
    )


def response(
    status=200,
    media_type="text/csv",
    content=None,
    headers=None,
):

    response_headers = {
        "Content-Type": media_type,
    }

    if headers is not None:
        response_headers.update(headers)

    if content is None:
        content = synthetic_csv()

    return httpx.Response(
        status,
        headers=response_headers,
        content=content,
    )


def test_valid_csv_response():

    item = response()

    result = process_vienna_response(item)

    assert result.station_count == 1
    assert result.quality.total == 11
    assert result.quality.valid == 11
    assert item.is_closed


@pytest.mark.parametrize(
    "media_type",
    [
        "text/csv",
        "text/csv; charset=windows-1252",
        "TEXT/CSV",
    ],
)
def test_supported_content_types(media_type):

    result = process_vienna_response(
        response(media_type=media_type)
    )

    assert result.quality.total == 11


@pytest.mark.parametrize(
    "media_type",
    [
        "",
        "text/html",
        "application/json",
        "application/xml",
        "application/octet-stream",
        "text/plain",
        "text/csvx",
    ],
)
def test_unsupported_content_types(media_type):

    item = response(media_type=media_type)

    with pytest.raises(ViennaProviderError):
        process_vienna_response(item)

    assert item.is_closed


@pytest.mark.parametrize(
    "status",
    [
        201,
        204,
        206,
        301,
        400,
        401,
        403,
        429,
        500,
        503,
    ],
)
def test_unexpected_status_rejected(status):

    item = response(status=status)

    with pytest.raises(ViennaProviderError):
        process_vienna_response(item)

    assert item.is_closed


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"x" * (MAX_CSV_BYTES + 1),
        b"invalid CSV",
        b"\x81",
    ],
)
def test_invalid_payload_rejected(content):

    item = response(content=content)

    with pytest.raises(ViennaProviderError):
        process_vienna_response(item)

    assert item.is_closed


@pytest.mark.parametrize(
    "encoding",
    ["gzip", "br", "deflate", "zstd"],
)
def test_compressed_response_rejected(encoding):

    item = httpx.Response(
        200,
        headers={
            "Content-Type": "text/csv",
            "Content-Encoding": encoding,
        },
        stream=httpx.ByteStream(b"test"),
    )

    with pytest.raises(ViennaProviderError):
        process_vienna_response(item)

    assert item.is_closed


def test_unbuffered_response_rejected():

    item = httpx.Response(
        200,
        headers={"Content-Type": "text/csv"},
        stream=httpx.ByteStream(synthetic_csv()),
    )

    with pytest.raises(
        ViennaProviderError,
        match="not buffered",
    ):
        process_vienna_response(item)

    assert item.is_closed


@pytest.mark.parametrize(
    "item",
    [None, {}, b"csv", "csv"],
)
def test_invalid_response_object(item):

    with pytest.raises(ViennaProviderError):
        process_vienna_response(item)


def test_public_provider_access_blocked():

    with patch(
        "citymind.ingestion.vienna_municipality.SecureHTTPClient"
    ) as client:

        with pytest.raises(
            ViennaProviderAccessDenied
        ):
            ingest_vienna_observations()

        client.assert_not_called()


@patch(
    "citymind.ingestion.vienna_municipality.require_provider_access"
)
def test_mocked_transport_integration(mock_access):

    mock_response = response()

    with patch(
        "citymind.ingestion.vienna_municipality.SecureHTTPClient"
    ) as factory:

        client = MagicMock()
        client.get.return_value = mock_response

        factory.return_value.__enter__.return_value = (
            client
        )

        result = _fetch_vienna_once()

        factory.assert_called_once_with(
            PROVIDER_ID,
            timeout=20.0,
        )

        client.get.assert_called_once_with(
            SOURCE_URL
        )

        assert result.quality.total == 11
        assert result.quality.valid == 11

        assert result.normalized_observations == ()
        assert result.historical_candidates == ()
        assert result.live_alert_candidates == ()

        factory.return_value.__exit__.assert_called_once()


@patch(
    "citymind.ingestion.vienna_municipality.require_provider_access"
)
def test_mocked_transport_invalid_response(mock_access):

    with patch(
        "citymind.ingestion.vienna_municipality.SecureHTTPClient"
    ) as factory:

        client = MagicMock()

        client.get.return_value = response(
            media_type="text/html"
        )

        factory.return_value.__enter__.return_value = (
            client
        )

        with pytest.raises(ViennaProviderError):
            _fetch_vienna_once()

        client.get.assert_called_once_with(
            SOURCE_URL
        )

        factory.return_value.__exit__.assert_called_once()


def test_analysis_gates_remain_closed():

    result = process_vienna_response(response())

    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()
    assert result.normalized_observations == ()
