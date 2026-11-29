"""Trusted local operator interface for CITYMIND actions."""

import argparse
import sqlite3
import os
from uuid import UUID

def main() -> None:
    parser = argparse.ArgumentParser(
        description="CITYMIND Human Approval Console"
    )

    commands = parser.add_subparsers(
        dest="command",
        required=True,
    )

    for name in (
        "show", "approve", "reject",
        "expire", "execute", "audit",
    ):
        command = commands.add_parser(name)
        command.add_argument("proposal_id", type=UUID)

        if name in ("approve", "reject"):
            command.add_argument(
                "--operator-id",
                required=True,
            )

    args = parser.parse_args()

    db_path = os.getenv(
        "CITYMIND_DB_PATH",
        "data/citymind_incidents.db",
    )

    if args.command == "show":
        import json
        from citymind.actions.repository import get_action_proposal

        proposal = get_action_proposal(
            args.proposal_id, db_path
        )

        if proposal is None:
            parser.exit(1, "Proposal not found\n")

        print(json.dumps(proposal, indent=2))
        return


    if args.command == "audit":
        import json
        from citymind.actions.repository import get_action_audit

        records = get_action_audit(
            args.proposal_id, db_path
        )

        print(json.dumps(records, indent=2))
        return


    if args.command in ("approve", "reject"):
        from datetime import datetime, timezone
        from citymind.actions.schemas import HumanApproval, ApprovalDecision
        from citymind.actions.repository import (
            get_action_proposal,
            _restore_proposal,
            save_human_approval,
        )

        record = get_action_proposal(args.proposal_id, db_path)

        if record is None:
            parser.exit(1, "Proposal not found\n")

        proposal = _restore_proposal(record)

        import json
        print(json.dumps(record, indent=2))

        try:
            confirmation = input(
                f"Confirm {args.command} [y/N]: "
            )
        except (EOFError, KeyboardInterrupt):
            parser.exit(1, "Decision cancelled\n")

        if confirmation.strip().lower() != "y":
            parser.exit(1, "Decision cancelled\n")

        approval = HumanApproval(
            proposal_id=args.proposal_id,
            decision=ApprovalDecision(args.command),
            operator_id=args.operator_id,
            decided_at=datetime.now(timezone.utc),
        )

        save_human_approval(proposal, approval, db_path)
        print("Human decision recorded:", args.command)
        return


    if args.command == "expire":
        from citymind.actions.executor import expire_action_proposal

        expired = expire_action_proposal(
            args.proposal_id, db_path
        )

        print("Proposal expired:", expired)
        return

    if args.command == "execute":
        import json
        from citymind.actions.executor import execute_approved_action

        result = execute_approved_action(
            args.proposal_id, db_path
        )

        print(json.dumps(result, indent=2))
        return


if __name__ == "__main__":
    try:
        main()
    except ValueError:
        raise SystemExit("Action rejected: invalid request or state") from None
    except (sqlite3.Error, OSError):
        raise SystemExit("Action repository unavailable") from None
