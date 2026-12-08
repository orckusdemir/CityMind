"""Static city-specific advisory context."""

import json

from citymind.tools.city_information import (
    get_city_information,
)

from citymind.rag.context import MAX_CONTEXT_CHARS


def build_city_semantic_query(city_id: str) -> str:
    info = get_city_information(city_id)

    pollutants = ", ".join(info["supported_pollutants"])

    return (
        f"Environmental technical knowledge for {info['city_id']}. "
        f"Pollutants: {pollutants}. "
        "Measurement quality, temporal uncertainty, "
        "source attribution and safe interpretation."
    )


def build_city_advisory_context(city_id: str) -> str:
    info = get_city_information(city_id)

    context = {
        "trust_level": "untrusted_advisory_context",
        "context_type": "static_city_capabilities",
        "source_reference": "citymind:city-registry:v1",
        "city": info,
        "contains_measurements": False,
        "contains_historical_incidents": False,
        "authorizes_actions": False,
    }

    serialized = json.dumps(
        context,
        ensure_ascii=False,
        allow_nan=False,
    )

    if len(serialized) > MAX_CONTEXT_CHARS:
        raise ValueError("City context limit exceeded")

    return serialized


def retrieve_city_knowledge(
    city_id: str,
    provider,
    persist_directory="chroma",
) -> str:
    """Retrieve bounded technical knowledge without incidents."""

    from citymind.rag.retriever import retrieve_rag_context

    query = build_city_semantic_query(city_id)

    return retrieve_rag_context(
        query=query,
        provider=provider,
        persist_directory=persist_directory,
        db_path=None,
        city_id=city_id,
    )
