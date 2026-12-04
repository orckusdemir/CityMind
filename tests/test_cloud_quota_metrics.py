"""Offline security tests for Azure quota metric validation."""

import importlib.util
from pathlib import Path
from datetime import datetime, timedelta, timezone

import pytest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "cloud_quota_metrics.py"
)


@pytest.fixture
def quota():
    spec = importlib.util.spec_from_file_location(
        "cloud_quota_metrics", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


START = datetime(
    2026, 12, 1, tzinfo=timezone.utc
)

END = START + timedelta(minutes=3)


def metric_response():
    return {
        "interval": "PT1M",
        "timespan": (
            "2026-12-01T00:00:00Z/"
            "2026-12-01T00:03:00Z"
        ),
        "value": [
            {
                "name": {"value": "Replicas"},
                "errorCode": "Success",
                "timeseries": [
                    {
                        "data": [
                            {
                                "timeStamp":
                                    "2026-12-01T00:00:00Z",
                                "maximum": 0,
                            },
                            {
                                "timeStamp":
                                    "2026-12-01T00:01:00Z",
                                "maximum": 1,
                            },
                            {
                                "timeStamp":
                                    "2026-12-01T00:02:00Z",
                                "maximum": 1,
                            },
                        ]
                    }
                ],
            }
        ],
    }


def points(data):
    return data["value"][0]["timeseries"][0]["data"]


def validate(quota, data):
    return quota.validate_series(
        data,
        "Replicas",
        START,
        END,
        "PT1M",
        "maximum",
    )


def test_valid_metric_series(quota):
    assert validate(quota, metric_response()) == 2


def test_zero_usage(quota):
    data = metric_response()

    for point in points(data):
        point["maximum"] = 0

    assert validate(quota, data) == 0


def test_wrong_interval_rejected(quota):
    data = metric_response()
    data["interval"] = "PT1H"

    with pytest.raises(ValueError):
        validate(quota, data)


def test_incomplete_timespan_rejected(quota):
    data = metric_response()
    data["timespan"] = (
        "2026-12-01T00:00:00Z/"
        "2026-12-01T00:02:00Z"
    )

    with pytest.raises(ValueError):
        validate(quota, data)


def test_missing_point_rejected(quota):
    data = metric_response()
    points(data).pop()

    with pytest.raises(ValueError):
        validate(quota, data)


def test_duplicate_timestamp_rejected(quota):
    data = metric_response()
    points(data)[1]["timeStamp"] = (
        points(data)[0]["timeStamp"]
    )

    with pytest.raises(ValueError):
        validate(quota, data)


def test_timestamp_gap_rejected(quota):
    data = metric_response()
    points(data)[1]["timeStamp"] = (
        "2026-12-01T00:05:00Z"
    )

    with pytest.raises(ValueError):
        validate(quota, data)


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        -1,
        float("nan"),
        float("inf"),
        float("-inf"),
        True,
        "1",
    ],
)
def test_invalid_metric_rejected(quota, invalid):
    data = metric_response()
    points(data)[1]["maximum"] = invalid

    with pytest.raises(ValueError):
        validate(quota, data)


def test_wrong_metric_name_rejected(quota):
    data = metric_response()
    data["value"][0]["name"]["value"] = "Requests"

    with pytest.raises(ValueError):
        validate(quota, data)


def test_azure_metric_error_rejected(quota):
    data = metric_response()
    data["value"][0]["errorCode"] = "Error"

    with pytest.raises(ValueError):
        validate(quota, data)


def test_empty_series_rejected(quota):
    data = metric_response()
    data["value"][0]["timeseries"] = []

    with pytest.raises(ValueError):
        validate(quota, data)


def test_multiple_series_rejected(quota):
    data = metric_response()
    series = data["value"][0]["timeseries"]
    series.append(series[0])

    with pytest.raises(ValueError):
        validate(quota, data)


def test_wrong_timezone_rejected(quota):
    data = metric_response()
    points(data)[0]["timeStamp"] = (
        "2026-12-01T00:00:00+03:00"
    )

    with pytest.raises(ValueError):
        validate(quota, data)


def test_missing_metric_value_rejected(quota):
    data = metric_response()
    del points(data)[1]["maximum"]

    with pytest.raises(ValueError):
        validate(quota, data)
