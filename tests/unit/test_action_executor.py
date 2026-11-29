"""Security integration tests for safe action execution."""

from datetime import datetime, timezone, timedelta
from uuid import uuid4

import pytest

from citymind.actions.schemas import (
    ActionProposal, ActionType,
    HumanApproval, ApprovalDecision,
)
from citymind.actions.repository import (
    save_action_proposal, save_human_approval,
    get_action_proposal, get_action_audit,
)
from citymind.actions.executor import execute_approved_action
from citymind.memory.database import save_incident


@pytest.mark.parametrize("historical", [False, True])
def test_safe_execution_lifecycle(tmp_path, historical):
    db = tmp_path / "actions.db"
    now = datetime.now(timezone.utc)
    measured = now - timedelta(days=30) if historical else now

    iid = save_incident(
        42.0, measured.isoformat(),
        "stale" if historical else "fresh",
        "high",
        "historical_analysis_only" if historical
        else "requires_investigation",
        db,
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

    with pytest.raises(ValueError, match="not approved"):
        execute_approved_action(p.proposal_id, db)

    a = HumanApproval(
        proposal_id=p.proposal_id,
        decision=ApprovalDecision.APPROVE,
        operator_id="local_operator",
        decided_at=datetime.now(timezone.utc),
    )
    save_human_approval(p, a, db)

    result = execute_approved_action(p.proposal_id, db)

    assert result["status"] == "executed"
    assert result["execution_mode"] == "simulation"
    assert result["is_fresh"] is (not historical)
    assert result["live_alert_permitted"] is False
    assert result["live_alert_created"] is False
    assert result["external_action_performed"] is False

    assert get_action_proposal(p.proposal_id, db)["status"] == "executed"

    with pytest.raises(ValueError, match="not approved"):
        execute_approved_action(p.proposal_id, db)

    audit = get_action_audit(p.proposal_id, db)
    assert len(audit) == 3
    assert audit[-1]["event_type"] == "action_executed"


def test_execution_rollback(tmp_path):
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
        action_type=ActionType.REQUEST_ADDITIONAL_DATA,
        reason="Verify measurement",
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
    save_human_approval(p, a, db)

    with closing(_connect(db)) as conn:
        with conn:
            conn.execute("""
                CREATE TRIGGER force_execution_failure
                BEFORE INSERT ON action_audit
                BEGIN
                    SELECT RAISE(ABORT, 'Forced audit failure');
                END
            """)

    with pytest.raises(sqlite3.IntegrityError,
                       match="Forced audit failure"):
        execute_approved_action(p.proposal_id, db)

    assert get_action_proposal(p.proposal_id, db)["status"] == "approved"
    assert len(get_action_audit(p.proposal_id, db)) == 2


def test_concurrent_execution(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    db = tmp_path / "actions.db"
    now = datetime.now(timezone.utc)

    iid = save_incident(
        42.0, now.isoformat(), "fresh",
        "high", "requires_investigation", db,
    )

    p = ActionProposal(
        proposal_id=uuid4(),
        incident_id=iid,
        action_type=ActionType.REQUEST_ADDITIONAL_DATA,
        reason="Verify measurement",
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
    save_human_approval(p, a, db)

    barrier = Barrier(2)

    def attempt():
        barrier.wait(timeout=5)
        try:
            return execute_approved_action(p.proposal_id, db)["status"]
        except ValueError as exc:
            assert "not approved" in str(exc)
            return "denied"

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(attempt) for _ in range(2)]
        results = [f.result(timeout=10) for f in futures]

    assert sorted(results) == ["denied", "executed"]
    assert get_action_proposal(p.proposal_id, db)["status"] == "executed"
    audit = get_action_audit(p.proposal_id, db)
    assert len(audit) == 3
    assert audit[-1]["event_type"] == "action_executed"


def test_expired_approved_action(tmp_path, monkeypatch):
    from citymind.actions import executor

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
    save_human_approval(p, a, db)

    class FutureClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return p.expires_at + timedelta(seconds=1)

    monkeypatch.setattr(executor, "datetime", FutureClock)

    with pytest.raises(ValueError, match="Proposal has expired"):
        execute_approved_action(p.proposal_id, db)

    assert get_action_proposal(p.proposal_id, db)["status"] == "expired"

    audit = get_action_audit(p.proposal_id, db)
    assert len(audit) == 3
    assert audit[-1]["event_type"] == "proposal_expired"
    assert audit[-1]["new_status"] == "expired"


@pytest.mark.parametrize("rejected", [True, False])
def test_execution_policy_rejection(tmp_path, rejected):
    db = tmp_path / "actions.db"
    now = datetime.now(timezone.utc)

    iid = save_incident(
        42.0, "invalid-timestamp", "fresh",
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
        decision=ApprovalDecision.REJECT if rejected
        else ApprovalDecision.APPROVE,
        operator_id="local_operator",
        decided_at=datetime.now(timezone.utc),
    )
    save_human_approval(p, a, db)

    if rejected:
        with pytest.raises(ValueError, match="not approved"):
            execute_approved_action(p.proposal_id, db)
        assert get_action_proposal(p.proposal_id, db)["status"] == "rejected"
        assert len(get_action_audit(p.proposal_id, db)) == 2
    else:
        result = execute_approved_action(p.proposal_id, db)
        assert result["status"] == "blocked"
        assert result["live_alert_created"] is False
        assert result["external_action_performed"] is False
        assert get_action_proposal(p.proposal_id, db)["status"] == "blocked"
        audit = get_action_audit(p.proposal_id, db)
        assert len(audit) == 3
        assert audit[-1]["event_type"] == "execution_blocked"
