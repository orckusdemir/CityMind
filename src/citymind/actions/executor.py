"""Safe execution of human-approved CITYMIND actions."""

import json
from citymind.actions.repository import _restore_proposal
from citymind.actions.repository import _connect
from citymind.actions.policy import validate_approval_policy
from citymind.actions.policy import ProposalExpiredError
from citymind.actions.policy import evaluate_action_freshness
from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing
from uuid import UUID

from citymind.actions.schemas import (
    ActionType,
    ActionStatus,
    HumanApproval,
    ApprovalDecision,
)
from citymind.memory.database import DEFAULT_DB_PATH


def _validate_execution_status(status: str) -> None:
    """Allow execution only for approved proposals."""
    if status != ActionStatus.APPROVED.value:
        raise ValueError("Proposal is not approved for execution")


def _restore_approval(record: dict) -> HumanApproval:
    """Reconstruct a validated approval from persistent storage."""
    return HumanApproval.model_validate(
        {
            "proposal_id": UUID(record["proposal_id"]),
            "decision": ApprovalDecision(record["decision"]),
            "operator_id": record["operator_id"],
            "decided_at": datetime.fromisoformat(record["decided_at"]),
        },
        strict=True,
    )


def _load_execution_context(connection, proposal_id: UUID):
    """Load proposal and approval within an active transaction."""
    if not connection.in_transaction:
        raise RuntimeError("Active transaction required")

    proposal = connection.execute(
        "SELECT * FROM action_proposals WHERE proposal_id = ?",
        (str(proposal_id),),
    ).fetchone()

    if proposal is None:
        raise ValueError("Proposal does not exist")

    _validate_execution_status(proposal["status"])

    approval = connection.execute(
        "SELECT * FROM human_approvals WHERE proposal_id = ?",
        (str(proposal_id),),
    ).fetchone()

    if approval is None:
        raise ValueError("Human approval does not exist")

    return dict(proposal), _restore_approval(dict(approval))




def _validate_execution_policy(connection, record, approval):
    """Recheck approval and incident safety before execution."""
    proposal = _restore_proposal(record)
    validate_approval_policy(proposal, approval)

    incident = connection.execute(
        "SELECT * FROM incidents WHERE id = ?",
        (proposal.incident_id,),
    ).fetchone()

    if incident is None:
        raise ValueError("Incident does not exist")

    freshness = evaluate_action_freshness(dict(incident))

    return {
        "incident_id": proposal.incident_id,
        "action_type": proposal.action_type.value,
        "data_status": freshness["status"],
        "is_fresh": freshness["is_fresh"],
        "live_alert_permitted": False,
    }


def _simulate_action(policy_result: dict) -> dict:
    """Simulate an allowed action without external side effects."""
    messages = {
        ActionType.REQUEST_HUMAN_REVIEW.value:
            "Human review request simulated",
        ActionType.REQUEST_ADDITIONAL_DATA.value:
            "Additional data request simulated",
    }

    action_type = policy_result["action_type"]

    if action_type not in messages:
        raise ValueError("Unsupported action")

    return {
        **policy_result,
        "status": ActionStatus.EXECUTED.value,
        "execution_mode": "simulation",
        "message": messages[action_type],
        "external_action_performed": False,
        "live_alert_created": False,
    }




def _persist_execution_result(connection, proposal_id, result):
    """Persist execution status and audit result atomically."""
    if not connection.in_transaction:
        raise RuntimeError("Active transaction required")

    cursor = connection.execute(
        """
        UPDATE action_proposals
        SET status = 'executed'
        WHERE proposal_id = ? AND status = 'approved'
        """,
        (str(proposal_id),),
    )

    if cursor.rowcount != 1:
        raise RuntimeError("Invalid execution transition")

    connection.execute(
        """
        INSERT INTO action_audit (
            proposal_id, event_type, previous_status,
            new_status, actor_id, details, occurred_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(proposal_id),
            "action_executed",
            "approved",
            "executed",
            "system",
            json.dumps(result, allow_nan=False),
            datetime.now(timezone.utc).isoformat(),
        ),
    )




def _execute_approved_action(
    proposal_id: UUID,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> dict:
    """Execute an approved action as an atomic local simulation."""
    if type(proposal_id) is not UUID:
        raise ValueError("Invalid proposal ID")

    if not Path(db_path).is_file():
        raise ValueError("Action repository does not exist")

    with closing(_connect(db_path)) as connection:
        with connection:
            connection.execute("BEGIN IMMEDIATE")

            record, approval = _load_execution_context(
                connection, proposal_id,
            )
            proposal = _restore_proposal(record)

            if datetime.now(timezone.utc) >= proposal.expires_at:
                _persist_expiration(connection, proposal_id)
                result = None
            else:
                try:
                    policy_result = _validate_execution_policy(
                        connection, record, approval,
                    )
                except ProposalExpiredError:
                    result = None
                except ValueError:
                    _persist_blocked_execution(connection, proposal_id)
                    return {
                        "status": "blocked",
                        "live_alert_created": False,
                        "external_action_performed": False,
                    }
                else:
                    result = _simulate_action(policy_result)
                    if type(result) is not dict:
                        raise RuntimeError("Invalid simulation result")
                    if result.get("status") != ActionStatus.EXECUTED.value:
                        raise RuntimeError("Invalid simulation status")

                if result is None or datetime.now(timezone.utc) >= proposal.expires_at:
                    _persist_expiration(connection, proposal_id)
                    result = None
                else:
                    _persist_execution_result(
                        connection, proposal_id, result,
                    )

    if result is None:
        raise ValueError("Proposal has expired")

    return result


def _persist_expiration(connection, proposal_id, previous_status='approved'):
    """Record proposal expiration within an active transaction."""
    if not connection.in_transaction:
        raise RuntimeError("Active transaction required")

    if previous_status not in ("pending", "approved"):
        raise ValueError("Invalid expiration source status")

    cursor = connection.execute(
        """
        UPDATE action_proposals
        SET status = 'expired'
        WHERE proposal_id = ? AND status = ?
        """,
        (str(proposal_id), previous_status),
    )

    if cursor.rowcount != 1:
        raise RuntimeError("Invalid expiration transition")

    connection.execute(
        """
        INSERT INTO action_audit (
            proposal_id, event_type, previous_status,
            new_status, actor_id, details, occurred_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(proposal_id),
            "proposal_expired",
            previous_status,
            "expired",
            "system",
            "Approval lifetime exceeded",
            datetime.now(timezone.utc).isoformat(),
        ),
    )


def expire_action_proposal(
    proposal_id: UUID,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> bool:
    """Expire an eligible proposal if its lifetime has ended."""
    if type(proposal_id) is not UUID:
        raise ValueError("Invalid proposal ID")

    if not Path(db_path).is_file():
        raise ValueError("Action repository does not exist")

    with closing(_connect(db_path)) as connection:
        with connection:
            connection.execute("BEGIN IMMEDIATE")

            row = connection.execute(
                "SELECT * FROM action_proposals WHERE proposal_id = ?",
                (str(proposal_id),),
            ).fetchone()

            if row is None:
                raise ValueError("Proposal does not exist")

            if row["status"] not in ("pending", "approved"):
                return False

            proposal = _restore_proposal(dict(row))

            if datetime.now(timezone.utc) < proposal.expires_at:
                return False

            _persist_expiration(
                connection, proposal_id, row["status"],
            )

    return True


def _persist_blocked_execution(connection, proposal_id):
    """Record a policy-blocked execution atomically."""
    if not connection.in_transaction:
        raise RuntimeError("Active transaction required")

    cursor = connection.execute(
        """
        UPDATE action_proposals
        SET status = 'blocked'
        WHERE proposal_id = ? AND status = 'approved'
        """,
        (str(proposal_id),),
    )

    if cursor.rowcount != 1:
        raise RuntimeError("Invalid blocked transition")

    connection.execute(
        """
        INSERT INTO action_audit (
            proposal_id, event_type, previous_status,
            new_status, actor_id, details, occurred_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(proposal_id),
            "execution_blocked",
            "approved",
            "blocked",
            "system",
            "Execution safety policy rejected the action",
            datetime.now(timezone.utc).isoformat(),
        ),
    )



def execute_approved_action(
    proposal_id: UUID,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> dict:
    """Execute through the existing policy and audit boundary."""

    from citymind.actions.audit import record_action_event
    from citymind.audit.schemas import AuditEventType

    try:
        result = _execute_approved_action(
            proposal_id,
            db_path,
        )

    except ValueError:
        record_action_event(
            AuditEventType.ACTION_BLOCKED,
            proposal_id,
            blocked=True,
        )
        raise

    if result.get("status") == "blocked":
        record_action_event(
            AuditEventType.ACTION_BLOCKED,
            proposal_id,
            blocked=True,
        )

    elif result.get("status") == ActionStatus.EXECUTED.value:
        record_action_event(
            AuditEventType.ACTION_EXECUTED,
            proposal_id,
            simulated=True,
        )

    return result
