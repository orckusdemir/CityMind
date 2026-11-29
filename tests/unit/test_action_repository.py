"""Integration checks for persistent human decisions."""

from datetime import datetime, timezone, timedelta
from uuid import uuid4

import pytest

from citymind.actions.schemas import (
    ActionProposal, ActionType,
    HumanApproval, ApprovalDecision,
)
from citymind.actions.repository import (
    save_action_proposal, save_human_approval,
    get_action_proposal, get_human_approval,
    get_action_audit,
)
from citymind.memory.database import save_incident


@pytest.mark.parametrize("decision,status", [
    (ApprovalDecision.APPROVE, "approved"),
    (ApprovalDecision.REJECT, "rejected"),
])
def test_human_decision_lifecycle(tmp_path, decision, status):
    db = tmp_path / "actions.db"
    now = datetime.now(timezone.utc)
    iid = save_incident(
        42.0, now.isoformat(), "fresh",
        "high", "requires_investigation", db,
    )
    proposal = ActionProposal(
        proposal_id=uuid4(),
        incident_id=iid,
        action_type=ActionType.REQUEST_HUMAN_REVIEW,
        reason="Review anomaly",
        created_at=now,
        expires_at=now + timedelta(minutes=15),
    )
    save_action_proposal(proposal, db)
    approval = HumanApproval(
        proposal_id=proposal.proposal_id,
        decision=decision,
        operator_id="local_operator",
        decided_at=datetime.now(timezone.utc),
    )

    save_human_approval(proposal, approval, db)
    assert get_action_proposal(proposal.proposal_id, db)["status"] == status
    assert get_human_approval(proposal.proposal_id, db)["decision"] == decision.value

    with pytest.raises(ValueError, match="Proposal is not pending"):
        save_human_approval(proposal, approval, db)

    audit = get_action_audit(proposal.proposal_id, db)
    assert len(audit) == 2
    assert audit[0]["event_type"] == "proposal_created"
    assert audit[1]["new_status"] == status


def test_approval_security_and_rollback(tmp_path):
    import sqlite3
    from contextlib import closing
    from citymind.actions.repository import _connect

    db = tmp_path / "actions.db"
    now = datetime.now(timezone.utc)
    iid = save_incident(
        42.0, now.isoformat(), "fresh",
        "high", "requires_investigation", db,
    )
    p = ActionProposal(
        proposal_id=uuid4(),
        incident_id=iid,
        action_type=ActionType.REQUEST_HUMAN_REVIEW,
        reason="Review anomaly",
        created_at=now,
        expires_at=now + timedelta(minutes=15),
    )
    save_action_proposal(p, db)
    a = HumanApproval(
        proposal_id=p.proposal_id,
        decision=ApprovalDecision.APPROVE,
        operator_id="local_operator",
        decided_at=datetime.now(timezone.utc),
    )

    changed = p.model_copy(update={"reason": "Changed"})
    with pytest.raises(ValueError, match="Proposal content mismatch"):
        save_human_approval(changed, a, db)

    with closing(_connect(db)) as conn:
        with conn:
            conn.execute("""
                CREATE TRIGGER force_audit_failure
                BEFORE INSERT ON action_audit
                BEGIN
                    SELECT RAISE(ABORT, 'Forced audit failure');
                END
            """)

    with pytest.raises(sqlite3.IntegrityError, match="Forced audit failure"):
        save_human_approval(p, a, db)

    assert get_human_approval(p.proposal_id, db) is None
    assert get_action_proposal(p.proposal_id, db)["status"] == "pending"
    assert len(get_action_audit(p.proposal_id, db)) == 1
