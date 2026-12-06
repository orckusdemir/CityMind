"""Offline Barcelona provider adapter security tests."""

import json

from datetime import date, datetime
from unittest.mock import MagicMock, patch

import httpx
import pytest

from citymind.ingestion.barcelona_json_parser import (
    HOURLY_FIELDS,
    MAX_JSON_BYTES,
)

from citymind.ingestion.barcelona_xvpca import (
    PROVIDER_ID,
    BarcelonaProviderError,
    BarcelonaProviderAccessDenied,
    process_barcelona_response,
    ingest_barcelona_observations,
    _fetch_barcelona_once,
)

from citymind.network.barcelona_query import (
    build_barcelona_url,
)


REQUESTED_DATE = date(2026, 12, 3)


def synthetic_record(**changes):

    item = {
        "codi_ine": "08019",
        "codi_eoi": "TEST01",
        "nom_estacio": "Synthetic Station",
        "data": "2026-12-03T00:00:00.000",
        "contaminant": "NO2",
        "magnitud": "8",
        "unitats": "µg/m³",
    }

    item.update({
        field: "12.5"
        for field in HOURLY_FIELDS
    })

    item.update(changes)

    return item


def synthetic_payload(**changes):

    return json.dumps(
        [synthetic_record(**changes)],
        ensure_ascii=False,
    ).encode("utf-8")


def response(
    status=200,
    media_type="application/json",
    content=None,
    headers=None,
):

    response_headers = {
        "Content-Type": media_type,
    }

    if headers is not None:
        response_headers.update(headers)

    if content is None:
        content = synthetic_payload()

    return httpx.Response(
        status,
        headers=response_headers,
        content=content,
    )


def process(item):

    return process_barcelona_response(
        item,
        REQUESTED_DATE,
    )


def test_valid_json_response():

    item = response()

    result = process(item)

    assert result.record_count == 1
    assert result.station_count == 1
    assert result.quality.total == 24
    assert result.quality.valid == 24
    assert item.is_closed


@pytest.mark.parametrize(
    "media_type",
    [
        "application/json",
        "APPLICATION/JSON",
        "application/json; charset=utf-8",
        'application/json; charset="UTF-8"',
        "application/json; CHARSET=UTF-8",
    ],
)
def test_supported_content_types(media_type):

    result = process(
        response(media_type=media_type)
    )

    assert result.quality.total == 24


@pytest.mark.parametrize(
    "media_type",
    [
        "",
        "text/html",
        "text/plain",
        "text/json",
        "application/xml",
        "application/octet-stream",
        "application/jsonx",
        "application/json; charset=cp1252",
        "application/json; charset=utf-16",
        "application/json; charset=ascii",
        "application/json; charset",
        "application/json; unknown=value",
        "application/json; charset=utf-8; charset=utf-8",
    ],
)
def test_unsupported_content_types(media_type):

    item = response(media_type=media_type)

    with pytest.raises(BarcelonaProviderError):
        process(item)

    assert item.is_closed


def test_duplicate_content_type_rejected():

    item = httpx.Response(
        200,
        headers=[
            ("Content-Type", "application/json"),
            ("Content-Type", "application/json"),
        ],
        content=synthetic_payload(),
    )

    with pytest.raises(BarcelonaProviderError):
        process(item)

    assert item.is_closed


@pytest.mark.parametrize(
    "status",
    [
        201, 204, 206, 301,
        400, 401, 403, 429,
        500, 503,
    ],
)
def test_unexpected_status_rejected(status):

    item = response(status=status)

    with pytest.raises(BarcelonaProviderError):
        process(item)

    assert item.is_closed


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"x" * (MAX_JSON_BYTES + 1),
        b"invalid JSON",
        b"\xff",
        b'{"h01":1,"h01":2}',
        b"[NaN]",
        b"{}",
    ],
)
def test_invalid_payload_rejected(content):

    item = response(content=content)

    with pytest.raises(BarcelonaProviderError):
        process(item)

    assert item.is_closed


@pytest.mark.parametrize(
    "encoding",
    ["gzip", "br", "deflate", "zstd"],
)
def test_compressed_response_rejected(encoding):

    item = httpx.Response(
        200,
        headers={
            "Content-Type": "application/json",
            "Content-Encoding": encoding,
        },
        stream=httpx.ByteStream(b"test"),
    )

    with pytest.raises(BarcelonaProviderError):
        process(item)

    assert item.is_closed


@pytest.mark.parametrize(
    "length",
    [
        "0",
        "-1",
        "invalid",
        "999999",
        "9" * 21,
        "1, 1",
    ],
)
def test_invalid_response_length(length):

    item = response(
        headers={
            "Content-Length": length,
        }
    )

    with pytest.raises(BarcelonaProviderError):
        process(item)

    assert item.is_closed


def test_duplicate_content_length_rejected():

    data = synthetic_payload()

    item = httpx.Response(
        200,
        headers=[
            ("Content-Type", "application/json"),
            ("Content-Length", str(len(data))),
            ("Content-Length", str(len(data))),
        ],
        content=data,
    )

    with pytest.raises(BarcelonaProviderError):
        process(item)

    assert item.is_closed


def test_unbuffered_response_rejected():

    item = httpx.Response(
        200,
        headers={
            "Content-Type": "application/json",
        },
        stream=httpx.ByteStream(
            synthetic_payload()
        ),
    )

    with pytest.raises(
        BarcelonaProviderError,
        match="not buffered",
    ):
        process(item)

    assert item.is_closed


@pytest.mark.parametrize(
    "item",
    [None, {}, b"json", "json"],
)
def test_invalid_response_object(item):

    with pytest.raises(BarcelonaProviderError):
        process(item)


@pytest.mark.parametrize(
    "requested_date",
    [
        None,
        True,
        "2026-12-03",
        datetime(2026, 12, 3),
    ],
)
def test_invalid_requested_date(requested_date):

    item = response()

    with pytest.raises(BarcelonaProviderError):

        process_barcelona_response(
            item,
            requested_date,
        )

    assert item.is_closed


@pytest.mark.parametrize(
    "changes",
    [
        {"codi_ine": "28079"},
        {"data": "2026-12-02T00:00:00.000"},
        {"contaminant": "UNKNOWN"},
        {"unitats": "ppm"},
    ],
)
def test_invalid_provider_record(changes):

    item = response(
        content=synthetic_payload(**changes)
    )

    with pytest.raises(BarcelonaProviderError):
        process(item)

    assert item.is_closed


@pytest.mark.parametrize(
    "entrypoint",
    [
        ingest_barcelona_observations,
        _fetch_barcelona_once,
    ],
)
def test_access_denied_before_client(entrypoint):

    with patch(
        "citymind.ingestion.barcelona_xvpca."
        "SecureHTTPClient"
    ) as factory:

        with pytest.raises(
            BarcelonaProviderAccessDenied
        ):
            entrypoint(REQUESTED_DATE)

        factory.assert_not_called()


def test_internal_access_denied_before_query():

    with patch(
        "citymind.ingestion.barcelona_xvpca."
        "build_barcelona_url"
    ) as builder:

        with pytest.raises(
            BarcelonaProviderAccessDenied
        ):
            _fetch_barcelona_once(
                REQUESTED_DATE
            )

        builder.assert_not_called()


def test_mocked_transport_integration():

    item = response()

    with (
        patch(
            "citymind.ingestion.barcelona_xvpca."
            "require_provider_access"
        ) as access,
        patch(
            "citymind.ingestion.barcelona_xvpca."
            "SecureHTTPClient"
        ) as factory,
    ):

        client = MagicMock()
        client.get.return_value = item

        factory.return_value.__enter__.return_value = (
            client
        )

        result = _fetch_barcelona_once(
            REQUESTED_DATE
        )

        access.assert_called_once_with(
            PROVIDER_ID
        )

        factory.assert_called_once_with(
            PROVIDER_ID,
            timeout=20.0,
        )

        client.get.assert_called_once_with(
            build_barcelona_url(
                REQUESTED_DATE
            )
        )

        assert result.quality.valid == 24
        assert result.requested_date == REQUESTED_DATE

        factory.return_value.__exit__.assert_called_once()

        assert item.is_closed


def test_mocked_invalid_transport_response():

    item = response(
        media_type="text/html"
    )

    with (
        patch(
            "citymind.ingestion.barcelona_xvpca."
            "require_provider_access"
        ),
        patch(
            "citymind.ingestion.barcelona_xvpca."
            "SecureHTTPClient"
        ) as factory,
    ):

        client = MagicMock()
        client.get.return_value = item

        factory.return_value.__enter__.return_value = (
            client
        )

        with pytest.raises(BarcelonaProviderError):
            _fetch_barcelona_once(
                REQUESTED_DATE
            )

        client.get.assert_called_once()

        factory.return_value.__exit__.assert_called_once()

        assert item.is_closed


def test_analysis_gates_remain_closed():

    result = process(response())

    assert result.normalized_observations == ()
    assert result.historical_candidates == ()
    assert result.live_alert_candidates == ()

    assert all(
        item.temporal.measured_at is None
        for item in result.measurements
    )


def test_empty_provider_dataset():

    result = process(
        response(content=b"[]")
    )

    assert result.record_count == 0
    assert result.quality.status == "empty"
    assert result.measurements == ()
