"""Fixture comparison and replay behavior at the synthetic trust boundary."""

import math
import socket
from dataclasses import asdict, replace
from datetime import timedelta
from fractions import Fraction
from itertools import permutations
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from citymind.actions import executor, repository as actions
from citymind.agents import graph, memory_node, proposal_node
from citymind.api.routers import investigations
from citymind.investigation import collector, evaluator, repository, service
from citymind.investigation.controller import admit_candidates
from citymind.investigation.fixture_comparison import (
    FIXTURE_REFERENCE_TIME,
    FixtureMeasurement,
    FixtureOutcome,
    FixtureReason,
    compare_fixtures,
)
from citymind.investigation.planner import EVIDENCE_SOURCES, EvidenceSource
from citymind.investigation.reporting import route_investigation_outcome
from citymind.investigation.synthetic_replay import (
    FixtureContext,
    FixtureWeather,
    ReplayReason,
    SyntheticReplayResult,
    run_synthetic_replay,
)
from citymind.memory import database, indexer, semantic_indexer, semantic_store, vector_store
from citymind.network.client import SecureHTTPClient
from citymind.runtime import budget as runtime_budget
from citymind.runtime.config import RuntimeLimits
from citymind.runtime.context import WorkflowRuntimeContext, active_runtime
from citymind.runtime.errors import AgentStepLimitExceeded, RuntimeDeadlineExceeded


AT = FIXTURE_REFERENCE_TIME - timedelta(minutes=15)
RETRIEVED = FIXTURE_REFERENCE_TIME.isoformat()
PRIMARY = FixtureMeasurement(
    "fixture-a", "stream-a", "evidence-a", "fixture-site", "pm25", "µg/m³",
    42.0, AT.isoformat(), RETRIEVED,
)
B = replace(PRIMARY, source="fixture-b", lineage="stream-b", evidence_id="evidence-b", value=44.0)
C = replace(PRIMARY, source="fixture-c", lineage="stream-c", evidence_id="evidence-c", value=43.0)
WEATHER = FixtureWeather("fixture-site", AT.isoformat(), RETRIEVED, 14, 63, 8)
HISTORY = replace(PRIMARY, observed_at=(AT - timedelta(hours=1)).isoformat(), value=39)


@pytest.mark.parametrize(
    "changes, reason",
    [
        ({"source": "fixture-a-alternate", "lineage": "stream-a-alternate"}, FixtureReason.NOT_INDEPENDENT),
        ({"source": "fixture-a-mirror", "lineage": "stream-a", "value": 42}, FixtureReason.NOT_INDEPENDENT),
        ({"source": "OpenAQ"}, FixtureReason.UNKNOWN_SOURCE),
        ({"source": ""}, FixtureReason.UNKNOWN_SOURCE),
        ({"source": ["fixture-b"]}, FixtureReason.UNKNOWN_SOURCE),
        ({"lineage": "stream-c"}, FixtureReason.INVALID_LINEAGE),
        ({"lineage": ""}, FixtureReason.INVALID_LINEAGE),
        ({"lineage": None}, FixtureReason.INVALID_LINEAGE),
        ({"pollutant": "pm10"}, FixtureReason.POLLUTANT),
        ({"unit": "mg/m³"}, FixtureReason.UNIT),
        ({"value": True}, FixtureReason.VALUE),
        ({"value": "44"}, FixtureReason.VALUE),
        ({"value": math.nan}, FixtureReason.VALUE),
        ({"value": math.inf}, FixtureReason.VALUE),
        ({"value": -math.inf}, FixtureReason.VALUE),
        ({"value": -0.01}, FixtureReason.VALUE),
        ({"value": 10_001}, FixtureReason.VALUE),
        ({"value": 10**400}, FixtureReason.VALUE),
        ({"location": "nearby"}, FixtureReason.LOCATION),
        ({"source": "fixture-remote", "lineage": "stream-remote", "location": "fixture-other-site"}, FixtureReason.LOCATION),
        ({"observed_at": "bad"}, FixtureReason.CHRONOLOGY),
        ({"observed_at": "2025-01-15T11:45:00.0000001Z"}, FixtureReason.CHRONOLOGY),
        ({"observed_at": "2025-01-15T11:45:00+00:60"}, FixtureReason.CHRONOLOGY),
        ({"observed_at": AT.replace(tzinfo=None).isoformat()}, FixtureReason.CHRONOLOGY),
        ({"observed_at": (FIXTURE_REFERENCE_TIME + timedelta(seconds=1)).isoformat()}, FixtureReason.CHRONOLOGY),
        ({"retrieved_at": (FIXTURE_REFERENCE_TIME + timedelta(microseconds=1)).isoformat()}, FixtureReason.CHRONOLOGY),
        ({"retrieved_at": (AT - timedelta(microseconds=1)).isoformat()}, FixtureReason.CHRONOLOGY),
    ],
)
def test_candidate_rejections(changes, reason):
    result = compare_fixtures(PRIMARY, (replace(B, **changes),))
    assert (result.outcome, result.reason) == (FixtureOutcome.REJECTED, reason)


@pytest.mark.parametrize("direction", [-1, 1])
@pytest.mark.parametrize("outside", [False, True])
def test_observation_window_edges(direction, outside):
    offset = timedelta(minutes=5, microseconds=int(outside)) * direction
    candidate = replace(B, observed_at=(AT + offset).isoformat())
    result = compare_fixtures(PRIMARY, (candidate,))
    if outside:
        assert (result.outcome, result.reason) == (FixtureOutcome.REJECTED, FixtureReason.TIME)
    else:
        assert result.outcome == FixtureOutcome.AGREEMENT


@pytest.mark.parametrize("direction", [-1, 1])
@pytest.mark.parametrize("outside", [False, True])
def test_agreement_edges(direction, outside):
    boundary = PRIMARY.value + 5 * direction
    value = math.nextafter(boundary, math.inf * direction) if outside else boundary
    result = compare_fixtures(PRIMARY, (replace(B, value=value),))
    assert result.outcome == (FixtureOutcome.DISAGREEMENT if outside else FixtureOutcome.AGREEMENT)


@pytest.mark.parametrize("value", [0, 10_000])
def test_fixture_value_endpoints(value):
    assert compare_fixtures(replace(PRIMARY, value=value), (replace(B, value=value),)).outcome == (
        FixtureOutcome.AGREEMENT
    )


@pytest.mark.parametrize("outside", [False, True])
def test_primary_freshness_boundary(outside):
    at = (FIXTURE_REFERENCE_TIME - timedelta(hours=24, microseconds=int(outside))).isoformat()
    result = compare_fixtures(replace(PRIMARY, observed_at=at), (replace(B, observed_at=at),))
    assert result.outcome == (FixtureOutcome.INSUFFICIENT if outside else FixtureOutcome.AGREEMENT)


@pytest.mark.parametrize(
    "other", [B, replace(B, evidence_id="new-id"), replace(B, observed_at="2025-01-15T13:45:00+02:00")],
    ids=["exact", "new-evidence-id", "equivalent-utc-instant"],
)
def test_duplicate_observation(other):
    result = compare_fixtures(PRIMARY, (B, other, C))
    assert (result.outcome, result.reason) == (FixtureOutcome.REJECTED, FixtureReason.DUPLICATE)


def test_evidence_id_does_not_define_identity():
    assert compare_fixtures(PRIMARY, (B, replace(C, evidence_id=B.evidence_id))).outcome == (
        FixtureOutcome.AGREEMENT
    )


def test_distinct_observations_from_one_stream_do_not_count_as_independent():
    later = replace(B, observed_at=(AT + timedelta(minutes=1)).isoformat())
    result = compare_fixtures(PRIMARY, (B, later))
    assert (result.outcome, result.reason) == (FixtureOutcome.REJECTED, FixtureReason.NOT_INDEPENDENT)


def test_same_sensor_contradiction_across_lineages_is_rejected():
    alternate = replace(
        PRIMARY, source="fixture-a-alternate", lineage="stream-a-alternate",
        evidence_id="alternate-id", value=90.0,
    )
    # Observation conflicts are keyed by stream and time. The shared sensor
    # blocks agreement even though these readings have distinct observation keys.
    result = compare_fixtures(PRIMARY, (alternate,))
    assert (result.outcome, result.reason) == (FixtureOutcome.REJECTED, FixtureReason.NOT_INDEPENDENT)


def test_candidates_cannot_share_a_sensor_across_distinct_lineages():
    alternate = replace(
        PRIMARY, source="fixture-a-alternate", lineage="stream-a-alternate",
        evidence_id="alternate-id", value=43.0,
    )
    for candidate in (PRIMARY, alternate):
        assert compare_fixtures(B, (candidate,)).outcome == FixtureOutcome.AGREEMENT

    for candidates in permutations((PRIMARY, alternate)):
        result = compare_fixtures(B, candidates)
        assert (result.outcome, result.reason) == (
            FixtureOutcome.REJECTED, FixtureReason.NOT_INDEPENDENT,
        )


@pytest.mark.parametrize(
    "value, outcome, reason",
    [
        (42, FixtureOutcome.REJECTED, FixtureReason.DUPLICATE),
        (43, FixtureOutcome.CONFLICT, FixtureReason.OBSERVATION_CONFLICT),
    ],
)
def test_published_mirror_keeps_observation_identity(value, outcome, reason):
    mirror = replace(PRIMARY, source="fixture-a-mirror", evidence_id="mirror-id", value=value)
    for ordering in permutations((PRIMARY, C, mirror)):
        result = compare_fixtures(B, ordering)
        assert (result.outcome, result.reason) == (outcome, reason)


@pytest.mark.parametrize(
    "candidates, outcome, reason",
    [
        ((B, C), FixtureOutcome.AGREEMENT, FixtureReason.WITHIN_TOLERANCE),
        ((B, replace(B, evidence_id="other", value=43), C), FixtureOutcome.CONFLICT, FixtureReason.OBSERVATION_CONFLICT),
        ((B, replace(C, value=65), replace(B, value=45)), FixtureOutcome.CONFLICT, FixtureReason.OBSERVATION_CONFLICT),
        ((B, replace(C, value=49)), FixtureOutcome.CONFLICT, FixtureReason.CANDIDATE_CONFLICT),
        ((replace(B, value=38), replace(C, value=46)), FixtureOutcome.CONFLICT, FixtureReason.CANDIDATE_CONFLICT),
        ((replace(B, value=62), replace(C, value=22)), FixtureOutcome.CONFLICT, FixtureReason.CANDIDATE_CONFLICT),
        ((replace(B, value=62), replace(C, value=65)), FixtureOutcome.DISAGREEMENT, FixtureReason.OUTSIDE_TOLERANCE),
        ((replace(B, value=62), replace(C, lineage=None)), FixtureOutcome.DISAGREEMENT, FixtureReason.OUTSIDE_TOLERANCE),
        ((B, replace(C, lineage=None)), FixtureOutcome.REJECTED, FixtureReason.INVALID_LINEAGE),
        ((replace(B, unit="bad"), replace(C, lineage=None)), FixtureOutcome.REJECTED, FixtureReason.INVALID_LINEAGE),
        ((), FixtureOutcome.INSUFFICIENT, FixtureReason.NO_CANDIDATE),
        ((B, C, B, C, B), FixtureOutcome.INSUFFICIENT, FixtureReason.CAPACITY),
    ],
)
def test_batch_outcome_is_independent_of_order(candidates, outcome, reason):
    for ordering in set(permutations(candidates)):
        result = compare_fixtures(PRIMARY, ordering)
        assert (result.outcome, result.reason) == (outcome, reason)


@pytest.fixture
def attach_budget():
    token = active_runtime.set(None)

    def attach(*, steps=3):
        budget = runtime_budget.RuntimeBudget(RuntimeLimits(
            max_agent_steps=steps, max_tool_calls=0, max_llm_calls=0,
        ))
        active_runtime.set(WorkflowRuntimeContext(budget))
        return budget

    try:
        yield attach
    finally:
        active_runtime.reset(token)


@pytest.fixture
def forbid_side_effects(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    boundaries = (
        (graph, "build_citymind_graph"),
        (collector, "read_source_records"),
        (database, "save_incident"), (memory_node, "save_incident"),
        (indexer, "index_sqlite_incident"), (memory_node, "index_sqlite_incident"),
        (vector_store, "save_incident_vector"),
        (semantic_indexer, "index_semantic_incident"), (semantic_store, "save_semantic_document"),
        (proposal_node, "action_proposal_node"), (actions, "save_action_proposal"),
        (executor, "execute_approved_action"), (executor, "_persist_execution_result"),
        (repository, "save_investigation"), (service, "save_investigation"),
        (investigations, "save_investigation"),
        (SecureHTTPClient, "__init__"), (socket.socket, "connect"),
    )
    spies = []
    for owner, name in boundaries:
        spy = Mock(side_effect=AssertionError(f"Unexpected replay boundary: {name}"))
        monkeypatch.setattr(owner, name, spy)
        spies.append(spy)
    yield
    for spy in spies:
        spy.assert_not_called()
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "candidates, outcome, reason, steps",
    [
        ((B, C), FixtureOutcome.AGREEMENT, FixtureReason.WITHIN_TOLERANCE, 3),
        ((B,), FixtureOutcome.AGREEMENT, FixtureReason.WITHIN_TOLERANCE, 3),
        ((replace(B, value=55),), FixtureOutcome.DISAGREEMENT, FixtureReason.OUTSIDE_TOLERANCE, 3),
        ((B, replace(C, value=55)), FixtureOutcome.CONFLICT, FixtureReason.CANDIDATE_CONFLICT, 3),
        ((B, B), FixtureOutcome.REJECTED, FixtureReason.DUPLICATE, 3),
        ((), FixtureOutcome.INSUFFICIENT, FixtureReason.NO_CANDIDATE, 3),
        ((B, C, B), FixtureOutcome.INSUFFICIENT, FixtureReason.CAPACITY, 1),
    ],
)
def test_isolated_replay(candidates, outcome, reason, steps, attach_budget, forbid_side_effects):
    budget = attach_budget()
    result = run_synthetic_replay(PRIMARY, candidates, weather=WEATHER, history=HISTORY)
    assert type(result) is SyntheticReplayResult
    assert (result.outcome, result.reason) == (outcome, reason)
    if steps == 3:
        assert result.context == FixtureContext(True, True)
        assert result.comparison == compare_fixtures(PRIMARY, candidates)
    else:
        assert result.context is result.comparison is None
    usage = budget.snapshot()
    assert usage["agent_steps"] == steps
    assert usage["tool_calls"] == usage["llm_calls"] == 0
    assert usage["termination_reason"] is None


@pytest.mark.parametrize(
    "weather, history, context",
    [
        (None, HISTORY, FixtureContext(False, True)),
        (WEATHER, None, FixtureContext(True, False)),
        (replace(WEATHER, location="nearby"), HISTORY, FixtureContext(False, True)),
        (replace(WEATHER, humidity_percent=True), HISTORY, FixtureContext(False, True)),
        (replace(WEATHER, observed_at=(AT - timedelta(hours=1, microseconds=1)).isoformat()), HISTORY, FixtureContext(False, True)),
        (WEATHER, PRIMARY, FixtureContext(True, False)),
        (WEATHER, replace(C, observed_at=HISTORY.observed_at), FixtureContext(True, False)),
        (WEATHER, replace(HISTORY, observed_at=(AT - timedelta(hours=24, microseconds=1)).isoformat()), FixtureContext(True, False)),
    ],
)
def test_replay_requires_both_context_records(weather, history, context, forbid_side_effects):
    result = run_synthetic_replay(PRIMARY, (B,), weather=weather, history=history)
    assert (result.outcome, result.reason) == (FixtureOutcome.INSUFFICIENT, ReplayReason.INCOMPLETE_CONTEXT)
    assert result.comparison.outcome == FixtureOutcome.AGREEMENT
    assert result.context == context


def test_replay_context_inclusive_edges(forbid_side_effects):
    weather = replace(WEATHER, observed_at=(AT - timedelta(hours=1)).isoformat())
    history = replace(HISTORY, observed_at=(AT - timedelta(hours=24)).isoformat())
    result = run_synthetic_replay(PRIMARY, (B,), weather=weather, history=history)
    assert result.outcome == FixtureOutcome.AGREEMENT
    assert result.context == FixtureContext(True, True)


@pytest.mark.parametrize("field", ["temperature_c", "humidity_percent", "wind_speed_kmh"])
@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf], ids=["nan", "pos-inf", "neg-inf"])
def test_replay_rejects_nonfinite_weather(field, value, forbid_side_effects):
    weather = replace(WEATHER, **{field: value})
    result = run_synthetic_replay(PRIMARY, (B,), weather=weather, history=HISTORY)

    assert (result.outcome, result.reason) == (
        FixtureOutcome.INSUFFICIENT, ReplayReason.INCOMPLETE_CONTEXT,
    )
    assert result.context == FixtureContext(False, True)
    assert result.comparison.outcome == FixtureOutcome.AGREEMENT


@pytest.mark.parametrize(
    "temperature, humidity, wind",
    [(-100, 0, 0), (70, 100, 500)],
    ids=["lower-bounds", "upper-bounds"],
)
def test_replay_accepts_weather_numeric_boundaries(temperature, humidity, wind, forbid_side_effects):
    weather = replace(WEATHER, temperature_c=temperature, humidity_percent=humidity, wind_speed_kmh=wind)
    result = run_synthetic_replay(PRIMARY, (B,), weather=weather, history=HISTORY)

    assert result.context == FixtureContext(True, True)
    assert result.outcome == FixtureOutcome.AGREEMENT


@pytest.mark.parametrize("outside", [False, True], ids=["exactly-one-hour", "one-microsecond-later"])
def test_replay_weather_later_observation_window(outside, forbid_side_effects):
    primary_at = FIXTURE_REFERENCE_TIME - timedelta(hours=2)
    primary = replace(PRIMARY, observed_at=primary_at.isoformat())
    candidate = replace(B, observed_at=primary.observed_at)
    history = replace(HISTORY, observed_at=(primary_at - timedelta(hours=1)).isoformat())
    weather_at = primary_at + timedelta(hours=1, microseconds=int(outside))
    weather = replace(WEATHER, observed_at=weather_at.isoformat())

    result = run_synthetic_replay(primary, (candidate,), weather=weather, history=history)

    assert result.context == FixtureContext(not outside, True)
    assert result.comparison.outcome == FixtureOutcome.AGREEMENT
    if outside:
        assert (result.outcome, result.reason) == (
            FixtureOutcome.INSUFFICIENT, ReplayReason.INCOMPLETE_CONTEXT,
        )
    else:
        assert result.outcome == FixtureOutcome.AGREEMENT


def test_replay_disagrees_when_float_subtraction_rounds_to_tolerance(forbid_side_effects):
    low, high = math.nextafter(0.5, 0.0), 5.5
    assert high - low == 5
    assert Fraction(high) - Fraction(low) > 5
    primary = replace(PRIMARY, value=low)
    candidate = replace(B, value=high)

    comparison = compare_fixtures(primary, (candidate,))
    assert (comparison.outcome, comparison.reason) == (
        FixtureOutcome.DISAGREEMENT, FixtureReason.OUTSIDE_TOLERANCE,
    )
    result = run_synthetic_replay(primary, (candidate,), weather=WEATHER, history=HISTORY)
    assert result.context == FixtureContext(True, True)
    assert result.comparison == comparison
    assert result.outcome == FixtureOutcome.DISAGREEMENT


def test_single_candidate_list_uses_existing_capacity_diagnostic(forbid_side_effects):
    assert compare_fixtures(PRIMARY, (B,)).outcome == FixtureOutcome.AGREEMENT
    # Wrong container type and excess records share one bounded reason code.
    candidates = [B]
    comparison = compare_fixtures(PRIMARY, candidates)
    assert (comparison.outcome, comparison.reason) == (FixtureOutcome.INSUFFICIENT, FixtureReason.CAPACITY)

    result = run_synthetic_replay(PRIMARY, candidates, weather=WEATHER, history=HISTORY)
    assert (result.outcome, result.reason) == (FixtureOutcome.INSUFFICIENT, FixtureReason.CAPACITY)
    assert result.context is result.comparison is None


def test_incomplete_context_preserves_conflict(forbid_side_effects):
    candidates = (B, replace(C, value=58))
    result = run_synthetic_replay(PRIMARY, candidates, weather=None, history=HISTORY)
    assert (result.outcome, result.reason) == (FixtureOutcome.CONFLICT, FixtureReason.CANDIDATE_CONFLICT)
    assert result.context == FixtureContext(False, True)


def test_replay_invalid_primary_stops_immediately(attach_budget, forbid_side_effects):
    budget = attach_budget()
    result = run_synthetic_replay(replace(PRIMARY, value=math.nan), (B,), weather=WEATHER, history=HISTORY)
    assert (result.outcome, result.reason) == (FixtureOutcome.INSUFFICIENT, FixtureReason.INVALID_PRIMARY)
    assert result.context is result.comparison is None
    assert budget.snapshot()["agent_steps"] == 1


def test_replay_exhaustion_preserves_first_cause(attach_budget, forbid_side_effects):
    budget = attach_budget(steps=2)
    with pytest.raises(AgentStepLimitExceeded):
        run_synthetic_replay(PRIMARY, (B,), weather=WEATHER, history=HISTORY)
    with pytest.raises(AgentStepLimitExceeded):
        budget.consume_tool_call()
    usage = budget.snapshot()
    assert usage["agent_steps"] == 2
    assert usage["tool_calls"] == usage["llm_calls"] == 0
    assert usage["termination_reason"] == AgentStepLimitExceeded().to_dict()


def test_replay_expiry_during_comparison_blocks_agreement(monkeypatch, attach_budget, forbid_side_effects):
    clock = Mock(side_effect=[0, 0, 0, 0, 60, 60])
    monkeypatch.setattr(runtime_budget, "time", SimpleNamespace(monotonic=clock))
    budget = attach_budget()
    with pytest.raises(RuntimeDeadlineExceeded):
        run_synthetic_replay(PRIMARY, (B,), weather=WEATHER, history=HISTORY)
    assert budget.snapshot()["agent_steps"] == 3
    assert budget.termination_reason == RuntimeDeadlineExceeded().to_dict()


def test_simulation_result_is_rejected_at_operational_router(forbid_side_effects):
    result = run_synthetic_replay(PRIMARY, (B,), weather=WEATHER, history=HISTORY)
    assert route_investigation_outcome(result) == "safe_stop"
    assert route_investigation_outcome(asdict(result)) == "safe_stop"


def test_simulation_agreement_is_ineligible_for_api_history(forbid_side_effects):
    result = run_synthetic_replay(PRIMARY, (B,), weather=WEATHER, history=HISTORY)
    assert result.outcome == FixtureOutcome.AGREEMENT
    assert result.context == FixtureContext(True, True)
    for candidate in (result, asdict(result)):
        assert investigations._safe_stop_history_receipt(candidate) == {
            "history_status": "not_applicable",
        }


def test_operational_independent_gap_cannot_be_settled_by_source_matching(monkeypatch):
    fixture_record = {
        "source": B.source, "kind": "synthetic_measurement", "evidence_id": B.evidence_id,
        "observed_at": B.observed_at, "payload": asdict(B),
    }
    assert set(EVIDENCE_SOURCES) == {"weather", "pm25_history"}
    for source in EVIDENCE_SOURCES.values():
        admitted = []
        assert admit_candidates(source, [fixture_record], admitted, 1)["status"] == "rejected"
        assert admitted == []

    gap = "independent_measurement"
    erroneous_source = EvidenceSource("weather", B.source, "synthetic_measurement", gap, 1)
    assert erroneous_source.matches(fixture_record)
    monkeypatch.setattr(evaluator, "EVIDENCE_SOURCES", {"erroneous": erroneous_source})
    assert evaluator.assess_gaps([gap], [fixture_record]) == {gap: "unavailable"}
