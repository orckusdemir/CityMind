"""Deterministic safety policies for CITYMIND actions."""

from datetime import timedelta

from citymind.actions.schemas import ActionType


ALLOWED_ACTIONS = frozenset({
    ActionType.REQUEST_HUMAN_REVIEW,
    ActionType.REQUEST_ADDITIONAL_DATA,
})

MAX_APPROVAL_LIFETIME = timedelta(minutes=30)


from datetime import datetime, timezone

from citymind.actions.schemas import ActionProposal


class ProposalExpiredError(ValueError):
    """The proposal approval lifetime has ended."""


def validate_proposal_policy(proposal: ActionProposal) -> None:
    if type(proposal) is not ActionProposal:
        raise ValueError("Invalid action proposal")

    if proposal.action_type not in ALLOWED_ACTIONS:
        raise ValueError("Action is not permitted")

    now = datetime.now(timezone.utc)

    if proposal.created_at > now:
        raise ValueError("Proposal created in the future")

    if proposal.expires_at <= now:
        raise ProposalExpiredError("Proposal has expired")

    lifetime = proposal.expires_at - proposal.created_at

    if not timedelta(0) < lifetime <= MAX_APPROVAL_LIFETIME:
        raise ValueError("Invalid proposal lifetime")


from citymind.actions.schemas import HumanApproval, ApprovalDecision


def validate_approval_policy(
    proposal: ActionProposal,
    approval: HumanApproval,
) -> None:
    validate_proposal_policy(proposal)

    if type(approval) is not HumanApproval:
        raise ValueError("Invalid human approval")

    if approval.proposal_id != proposal.proposal_id:
        raise ValueError("Approval proposal mismatch")

    if approval.decision is not ApprovalDecision.APPROVE:
        raise ValueError("Action is not approved")

    now = datetime.now(timezone.utc)

    if not proposal.created_at <= approval.decided_at <= now:
        raise ValueError("Invalid approval timestamp")

    if now >= proposal.expires_at:
        raise ProposalExpiredError("Approval has expired")


from pathlib import Path
from citymind.memory.database import get_incident, DEFAULT_DB_PATH


def validate_incident_policy(
    proposal: ActionProposal,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> dict:
    validate_proposal_policy(proposal)

    incident = get_incident(proposal.incident_id, db_path)

    if incident is None:
        raise ValueError("Incident does not exist")

    return incident


from citymind.ingestion.data_quality import check_measurement_freshness


def evaluate_action_freshness(incident: dict) -> dict:
    measurement = {
        "period": {
            "datetimeTo": {
                "utc": incident["measured_at"],
            },
        },
    }

    return check_measurement_freshness(measurement)

def validate_action_policy(
    proposal: ActionProposal,
    approval: HumanApproval,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> dict:
    validate_approval_policy(proposal, approval)

    incident = validate_incident_policy(proposal, db_path)
    freshness = evaluate_action_freshness(incident)

    return {
        "incident_id": proposal.incident_id,
        "action_type": proposal.action_type.value,
        "data_status": freshness["status"],
        "is_fresh": freshness["is_fresh"],
        "live_alert_permitted": False,
    }
