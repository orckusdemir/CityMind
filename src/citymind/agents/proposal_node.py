"""Deterministic action proposal generation."""

from types import MappingProxyType

from citymind.actions.schemas import ActionType


DECISION_ACTION_MAP = MappingProxyType({
    "requires_investigation": ActionType.REQUEST_HUMAN_REVIEW,
    "monitor_closely": ActionType.REQUEST_ADDITIONAL_DATA,
})


def select_proposal_action(state: dict) -> ActionType | None:
    """Select an allowed action from deterministic state."""

    if state.get("memory_status") != "saved":
        return None

    incident_id = state.get("incident_id")

    if type(incident_id) is not int:
        return None

    if not 1 <= incident_id <= 2**63 - 1:
        return None

    analysis = state.get("analysis")

    if type(analysis) is not dict:
        return None

    if analysis.get("data_status") != "fresh":
        return None

    decision = state.get("decision")

    if type(decision) is not str:
        return None

    return DECISION_ACTION_MAP.get(decision)


def validate_proposal_incident(state: dict, db_path) -> bool:
    """Verify persisted incident before proposal creation."""

    from citymind.memory.database import get_incident
    from citymind.actions.policy import evaluate_action_freshness

    incident = get_incident(state["incident_id"], db_path)

    if incident is None:
        return False

    if incident["decision"] != state["decision"]:
        return False

    if incident["data_status"] != "fresh":
        return False

    if incident["severity"] != state["analysis"].get("severity"):
        return False

    freshness = evaluate_action_freshness(incident)

    return freshness["is_fresh"] is True


def build_action_proposal(state: dict):
    """Build a pending proposal from eligible state."""

    from datetime import datetime, timedelta, timezone
    from uuid import uuid4
    from citymind.actions.schemas import ActionProposal
    from citymind.actions.policy import validate_proposal_policy

    action_type = select_proposal_action(state)

    if action_type is None:
        return None

    now = datetime.now(timezone.utc)

    proposal = ActionProposal(
        proposal_id=uuid4(),
        incident_id=state["incident_id"],
        action_type=action_type,
        reason=f"Deterministic decision: {state['decision']}",
        created_at=now,
        expires_at=now + timedelta(minutes=15),
    )

    validate_proposal_policy(proposal)

    return proposal


def action_proposal_node(state: dict, db_path) -> dict:
    """Create and persist an eligible action proposal."""

    import sqlite3
    from citymind.actions.repository import save_action_proposal

    result = {
        "proposal_status": "skipped",
        "action_proposal_id": None,
    }

    if select_proposal_action(state) is None:
        return result

    try:
        if not validate_proposal_incident(state, db_path):
            return result

        proposal = build_action_proposal(state)

        if proposal is None:
            return result

        save_action_proposal(proposal, db_path)

    except (ValueError, sqlite3.Error, OSError):
        return {
            **result,
            "proposal_status": "unavailable",
        }

    return {
        "proposal_status": "created",
        "action_proposal_id": str(proposal.proposal_id),
    }
