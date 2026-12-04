"""Strict JSON object decoding security tests."""

import json

import pytest

from citymind.ingestion.izmir_municipality import (
    IzmirDataError,
    reject_duplicate_json_keys,
)


@pytest.mark.parametrize(
    "payload",
    [
        '{"a": 1, "a": 2}',
        '{"a": 1, "a": 1}',
        '{"OlcumDegeri": "11", "OlcumDegeri": "999"}',
        '{"GazId": 1, "GazId": 2}',
        '{"BolgeId": 6, "BolgeId": 7}',
        '{"nested": {"a": 1, "a": 2}}',
        '[{"a": 1, "a": 2}]',
        r'{"a": 1, "\u0061": 2}',
    ],
)
def test_duplicate_json_keys_rejected(payload):
    with pytest.raises(
        IzmirDataError,
        match="Duplicate JSON object key",
    ):
        json.loads(
            payload,
            object_pairs_hook=reject_duplicate_json_keys,
        )


@pytest.mark.parametrize(
    "payload,expected",
    [
        ('{}', {}),
        ('{"a": 1, "b": 2}', {"a": 1, "b": 2}),
        ('[{"a": 1}, {"a": 2}]', [{"a": 1}, {"a": 2}]),
    ],
)
def test_unique_json_keys_accepted(payload, expected):
    assert json.loads(
        payload,
        object_pairs_hook=reject_duplicate_json_keys,
    ) == expected
