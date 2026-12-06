"""Izmir audit attribution and metadata security."""

import pytest

from citymind.audit.metadata import (
    sanitize_audit_metadata,
)
from citymind.audit.instrumentation import (
    instrument_operation,
)
from citymind.audit.schemas import AuditComponent

from citymind.network.errors import (
    ResponseLimitExceeded,
)


def test_izmir_provider_preserved():
    assert sanitize_audit_metadata({
        "provider": "izmir_municipality"
    }) == {
        "provider": "izmir_municipality"
    }


def test_response_limit_error_preserved():
    assert sanitize_audit_metadata({
        "error_code": "response_limit_exceeded"
    }) == {
        "error_code": "response_limit_exceeded"
    }


@pytest.mark.parametrize(
    "provider",
    ["unknown", "IZMIR_MUNICIPALITY", None, 123],
)
def test_unapproved_provider_rejected(provider):
    assert sanitize_audit_metadata({
        "provider": provider
    }) == {}


def test_unknown_error_code_rejected():
    assert sanitize_audit_metadata({
        "error_code": "untrusted_error"
    }) == {}


def test_sensitive_metadata_removed():
    result = sanitize_audit_metadata({
        "provider": "izmir_municipality",
        "api_key": "synthetic-secret",
        "authorization": "synthetic-token",
        "raw_payload": "untrusted-data",
        "url": "https://example.com/",
    })

    assert result == {
        "provider": "izmir_municipality"
    }


def test_successful_network_audit(monkeypatch):
    events = []

    def capture(
        event_type, component, outcome, **kwargs
    ):
        events.append({
            "event_type": event_type.value,
            "metadata": sanitize_audit_metadata(
                kwargs.get("metadata")
            ),
        })
        return True

    monkeypatch.setattr(
        "citymind.audit.instrumentation.record_audit_event",
        capture,
    )

    class FakeClient:
        _provider = "izmir_municipality"

        @instrument_operation(
            AuditComponent.NETWORK,
            method="GET",
        )
        def get(self):
            return "success"

    assert FakeClient().get() == "success"

    assert len(events) == 2

    assert events[0]["event_type"] == "network.request"
    assert events[1]["event_type"] == "network.completed"

    for event in events:
        assert event["metadata"]["provider"] == (
            "izmir_municipality"
        )


def test_response_limit_failure_audit(monkeypatch):
    events = []

    def capture(
        event_type, component, outcome, **kwargs
    ):
        events.append({
            "event_type": event_type.value,
            "metadata": sanitize_audit_metadata(
                kwargs.get("metadata")
            ),
        })
        return True

    monkeypatch.setattr(
        "citymind.audit.instrumentation.record_audit_event",
        capture,
    )

    class FakeClient:
        _provider = "izmir_municipality"

        @instrument_operation(
            AuditComponent.NETWORK,
            method="GET",
        )
        def get(self):
            raise ResponseLimitExceeded()

    with pytest.raises(ResponseLimitExceeded):
        FakeClient().get()

    assert len(events) == 2

    assert events[-1]["event_type"] == "network.failed"

    assert events[-1]["metadata"]["provider"] == (
        "izmir_municipality"
    )

    assert events[-1]["metadata"]["error_code"] == (
        "response_limit_exceeded"
    )
