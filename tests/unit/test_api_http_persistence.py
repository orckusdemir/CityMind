"""Operational graph execution and isolated SQLite side effects over HTTP."""

import sqlite3
from contextlib import closing
from datetime import timedelta
from unittest.mock import Mock
from uuid import UUID

import pytest

from api_http_test_support import (
    ABSENT_UUID,
    API,
    INVESTIGATIONS,
    MEASURED_AT,
    NOW,
    OPERATOR_HEADERS,
    OPERATOR_KEY,
    VALID_PM,
    VIEWER_KEY,
    api_http_app,
    api_http_client,
    assert_error,
    assert_safe_stop,
    domain_guard,
    enabled_investigations,
    fixed_measurement_clock,
    investigation_context,
    no_domain_calls,
)


def test_safe_stop_persists_one_shared_history_record(
    api_http_client, enabled_investigations, investigation_context, domain_guard, tmp_path,
):
    from citymind.investigation.repository import list_investigations

    with domain_guard(graph=1, history=1) as calls:
        response = api_http_client.post(INVESTIGATIONS, headers=OPERATOR_HEADERS, json=VALID_PM)
    payload = assert_safe_stop(response, "saved")
    result = payload["result"]
    assert result["investigation_gaps"] == ["independent_measurement"]
    assert result["investigation_attempted_sources"] == ["weather", "pm25_history"]
    assert result["investigation_round"] == 2

    history_id = payload["history_id"]
    assert str(UUID(history_id)) == history_id
    (stored,) = list_investigations(db_path=tmp_path / "investigations.db")
    assert str(stored.investigation_id) == history_id
    assert stored.measurement_origin == "user_supplied"
    assert stored.measurement_value == VALID_PM["value"]
    assert stored.measured_at == MEASURED_AT
    assert stored.incident_id is None
    assert stored.decision == result["decision"]
    assert stored.remaining_gaps == ("independent_measurement",)
    assert {item.source for item in stored.evidence} == {"OpenAQ", "Open-Meteo"}
    assert calls["save_investigation"].call_args.args == (stored,)

    with domain_guard():
        for key in (VIEWER_KEY, OPERATOR_KEY):
            headers = {"X-API-Key": key}
            listing = api_http_client.get(INVESTIGATIONS, headers=headers)
            detail = api_http_client.get(f"{INVESTIGATIONS}/{history_id}", headers=headers)
            assert listing.status_code == detail.status_code == 200
            assert detail.json() == stored.model_dump(mode="json")
            assert listing.json() == {"count": 1, "investigations": [detail.json()]}


@pytest.mark.parametrize("failure", ["filesystem", "corrupt", "acknowledgement-loss"])
def test_expected_history_failures_preserve_completed_safe_stop(
    failure, api_http_client, enabled_investigations, investigation_context, domain_guard, tmp_path, caplog,
):
    from citymind.investigation.repository import list_investigations, save_investigation

    private_detail = "private-test-storage-location"
    history_path = tmp_path / "investigations.db"
    corrupt_bytes = b"fixture that is not a SQLite database"
    if failure == "corrupt":
        history_path.write_bytes(corrupt_bytes)
        writer = None
    elif failure == "filesystem":
        writer = Mock(side_effect=OSError(private_detail))
    else:
        def writer(record):
            save_investigation(record)
            raise sqlite3.OperationalError(private_detail)

    with domain_guard(graph=1, history=1, history_writer=writer) as calls:
        response = api_http_client.post(INVESTIGATIONS, headers=OPERATOR_HEADERS, json=VALID_PM)
    payload = assert_safe_stop(response, "unavailable")
    assert payload["result"]["investigation_gaps"] == ["independent_measurement"]
    assert payload["result"]["report"]["value"] == VALID_PM["value"]
    assert private_detail not in response.text
    assert private_detail not in caplog.text

    if failure == "corrupt":
        assert history_path.read_bytes() == corrupt_bytes
    elif failure == "filesystem":
        assert not history_path.exists()
    else:
        (stored,) = list_investigations(db_path=history_path)
        assert calls["save_investigation"].call_args.args == (stored,)
        assert str(stored.investigation_id) not in response.text


@pytest.mark.parametrize(
    "value,measured_at,decision,data_status",
    [
        pytest.param(10.0, MEASURED_AT, "no_action_required", "fresh", id="normal"),
        pytest.param(42.0, NOW - timedelta(hours=25), "historical_analysis_only", "stale", id="historical"),
    ],
)
def test_ordinary_results_keep_incident_persistence(
    value, measured_at, decision, data_status, api_http_client, enabled_investigations, domain_guard, tmp_path,
):
    with domain_guard(graph=1, incident=1) as calls:
        response = api_http_client.post(
            INVESTIGATIONS, headers=OPERATOR_HEADERS,
            json={"value": value, "measured_at": measured_at.isoformat()},
        )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["history_status"] == "not_applicable"
    assert "history_id" not in payload
    result = payload["result"]
    assert result["decision"] == result["report"]["decision"] == decision
    assert result["memory_status"] == "saved"
    incident_id = result["incident_id"]
    assert type(incident_id) is int and incident_id > 0
    assert calls["save_incident_vector"].call_args.kwargs["incident_id"] == incident_id
    assert not (tmp_path / "investigations.db").exists()

    path = tmp_path / "incidents.db"
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
        assert connection.execute(
            "SELECT id, measurement_value, measured_at, decision, data_status FROM incidents",
        ).fetchall() == [(incident_id, value, measured_at.isoformat(), decision, data_status)]

    with domain_guard():
        stored = api_http_client.get(f"{API}/incidents/{incident_id}", headers=OPERATOR_HEADERS)
    assert stored.status_code == 200
    assert stored.json()["decision"] == decision


def test_history_reads_handle_missing_and_corrupt_storage(api_http_client, domain_guard, tmp_path):
    detail_path = f"{INVESTIGATIONS}/{ABSENT_UUID}"
    with domain_guard():
        listing = api_http_client.get(INVESTIGATIONS, headers=OPERATOR_HEADERS)
        assert listing.status_code == 200
        assert listing.json() == {"count": 0, "investigations": []}
        missing = api_http_client.get(detail_path, headers=OPERATOR_HEADERS)
        assert_error(missing, 404, "Investigation not found")

    history_path = tmp_path / "investigations.db"
    assert not history_path.exists()
    history_path.write_bytes(b"fixture that is not a SQLite database")

    with domain_guard():
        listing = api_http_client.get(INVESTIGATIONS, headers=OPERATOR_HEADERS)
        assert_error(listing, 503, "Investigation history unavailable")
        detail = api_http_client.get(detail_path, headers=OPERATOR_HEADERS)
        assert_error(detail, 503, "Investigation record unavailable")


@pytest.mark.parametrize("failure", ["unexpected-exception", "inconsistent-receipt"])
@pytest.mark.usefixtures("enabled_investigations", "investigation_context")
def test_unexpected_persistence_failure_is_sanitized(
    failure, api_http_client, domain_guard, caplog, tmp_path,
):
    private_detail = "private-test-history-failure"
    writer = (
        Mock(side_effect=RuntimeError(private_detail))
        if failure == "unexpected-exception"
        else Mock(return_value=private_detail)
    )
    with domain_guard(graph=1, history=1, history_writer=writer):
        response = api_http_client.post(INVESTIGATIONS, headers=OPERATOR_HEADERS, json=VALID_PM)

    assert_error(response, 500, "Investigation execution failed")
    assert private_detail not in caplog.text
    assert not (tmp_path / "investigations.db").exists()
