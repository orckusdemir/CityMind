"""Offline multi-city application integration tests."""

import json

import pytest

from citymind.agents.multi_city import run_multi_city_agent
from citymind.tools.city_information import get_city_information
from citymind.tools.validation import validate_tool_arguments
from citymind.tools.result_validation import (
    validate_city_information_result,
)
from citymind.mcp.errors import MCPInvalidResponseError
from citymind.rag.city_context import (
    build_city_semantic_query,
    build_city_advisory_context,
)
from citymind.rag.context import MAX_CONTEXT_CHARS
from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
)

from test_city_execution import (
    setup,
    all_inputs,
    POLICY,
    NOW,
)


CITIES = ("izmir", "vienna", "barcelona")


def test_agent_core_only(tmp_path):
    manager, _, quota = setup(tmp_path)

    result = run_multi_city_agent(
        manager, all_inputs(), now=NOW, **POLICY
    )

    assert result["core_available"]
    assert result["status"] == "degraded"
    assert result["reserved_units"] == 1
    assert len(result["cities"]) == 3

    assert quota.snapshot(
        "izmir", now=NOW
    ).global_used == 1


def test_agent_all_cities(tmp_path):
    manager, _, _ = setup(
        tmp_path,
        active=("vienna", "barcelona"),
    )

    result = run_multi_city_agent(
        manager, all_inputs(), now=NOW, **POLICY
    )

    assert result["reserved_units"] == 3
    assert result["mode"] == "synthetic_offline"

    for city in result["cities"]:
        assert city["live_alert_allowed"] is False
        assert city["exact_measurement_time_verified"] is False
        assert "payload" not in city
        assert "observations" not in city

    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize(
    "origin",
    [DataOrigin.REAL_PROVIDER, DataOrigin.UNKNOWN, "synthetic_fixture"],
)
def test_agent_blocks_untrusted_origin(tmp_path, origin):
    manager, _, quota = setup(tmp_path)

    with pytest.raises(PermissionError):
        run_multi_city_agent(
            manager,
            all_inputs(),
            now=NOW,
            origin=origin,
            purpose=DataUsagePurpose.OFFLINE_TEST,
        )

    assert quota.snapshot(
        "izmir", now=NOW
    ).global_used == 0


def test_agent_blocks_real_usage(tmp_path):
    manager, _, _ = setup(tmp_path)

    with pytest.raises(PermissionError):
        run_multi_city_agent(
            manager,
            all_inputs(),
            now=NOW,
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose=DataUsagePurpose.PERSISTENT_STORAGE,
        )


@pytest.mark.parametrize("city", CITIES)
def test_city_information(city):
    info = get_city_information(city)

    assert info["city_id"] == city
    assert info["supported_pollutants"]
    assert info["network_authorized"] is False
    assert info["license_verified"] is False
    assert info["live_alert_allowed"] is False


@pytest.mark.parametrize("city", CITIES)
def test_mcp_arguments(city):
    assert validate_tool_arguments(
        "get_city_information",
        {"city_id": city},
    ) == {"city_id": city}


@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {"city_id": "unknown"},
        {"city_id": True},
        {"city_id": "izmir", "activate": True},
        {"city_id": "izmir", "payload": []},
    ],
)
def test_invalid_mcp_arguments(arguments):
    with pytest.raises((ValueError, TypeError)):
        validate_tool_arguments(
            "get_city_information", arguments
        )


@pytest.mark.parametrize("city", CITIES)
def test_mcp_result_validation(city):
    info = get_city_information(city)

    assert validate_city_information_result(
        info, city
    ) == info


@pytest.mark.parametrize(
    "field,value",
    [
        ("network_authorized", True),
        ("license_verified", True),
        ("live_alert_allowed", True),
        ("city_id", "vienna"),
        ("supported_pollutants", ["fabricated"]),
        ("schema_version", True),
    ],
)
def test_mcp_tampering_blocked(field, value):
    info = get_city_information("izmir")
    info[field] = value

    with pytest.raises(MCPInvalidResponseError):
        validate_city_information_result(info, "izmir")


@pytest.mark.parametrize("city", CITIES)
def test_rag_city_context(city):
    raw = build_city_advisory_context(city)
    context = json.loads(raw)

    assert len(raw) <= MAX_CONTEXT_CHARS
    assert context["city"]["city_id"] == city
    assert context["contains_measurements"] is False
    assert context["contains_historical_incidents"] is False
    assert context["authorizes_actions"] is False


@pytest.mark.parametrize("city", CITIES)
def test_rag_query(city):
    query = build_city_semantic_query(city)

    assert city in query

    for pollutant in get_city_information(city)[
        "supported_pollutants"
    ]:
        assert pollutant in query


def test_rag_invalid_city():
    with pytest.raises(ValueError):
        build_city_advisory_context("unknown")


def test_mcp_server_tool():
    from citymind.mcp.server import (
        get_city_information as mcp_city_information,
    )

    assert mcp_city_information("izmir") == (
        get_city_information("izmir")
    )


@pytest.mark.parametrize("city", CITIES)
def test_mcp_client_roundtrip(city):
    import asyncio

    from citymind.mcp.client import call_citymind_mcp_tool

    result = asyncio.run(
        call_citymind_mcp_tool(
            "get_city_information",
            {"city_id": city},
        )
    )

    assert result == get_city_information(city)


@pytest.mark.parametrize("city", CITIES)
def test_city_knowledge_retrieval(tmp_path, city):
    from citymind.knowledge.indexer import index_knowledge_base
    from citymind.rag.city_context import retrieve_city_knowledge
    from test_rag_context import StubEmbeddingProvider

    provider = StubEmbeddingProvider()
    directory = tmp_path / "knowledge"

    indexed = index_knowledge_base(
        provider,
        persist_directory=directory,
    )

    assert indexed

    raw = retrieve_city_knowledge(
        city,
        provider,
        persist_directory=directory,
    )

    context = json.loads(raw)

    assert len(raw) <= MAX_CONTEXT_CHARS
    assert context["trust_level"] == (
        "untrusted_advisory_context"
    )

    assert context["documents"]

    for document in context["documents"]:
        assert document["source_type"] == "knowledge"
        assert document["historical"] is False
        assert document["source_reference"]


def test_city_retrieval_excludes_incidents(tmp_path):
    from citymind.memory.database import save_incident
    from citymind.memory.semantic_indexer import (
        index_semantic_incident,
    )
    from citymind.rag.city_context import retrieve_city_knowledge
    from test_rag_context import StubEmbeddingProvider

    provider = StubEmbeddingProvider()
    db_path = tmp_path / "incidents.db"
    directory = tmp_path / "semantic"

    incident_id = save_incident(
        measurement_value=42.0,
        measured_at="2022-01-01T12:00:00Z",
        data_status="stale",
        severity="high",
        decision="historical_analysis_only",
        db_path=db_path,
    )

    index_semantic_incident(
        incident_id,
        provider,
        db_path,
        directory,
    )

    raw = retrieve_city_knowledge(
        "izmir",
        provider,
        persist_directory=directory,
    )

    assert json.loads(raw)["documents"] == []
