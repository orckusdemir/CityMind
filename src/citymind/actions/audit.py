"""Bridge committed action transitions to security telemetry."""

from uuid import UUID

from citymind.audit.integration import record_audit_event
from citymind.audit.schemas import (
    AuditComponent,
    AuditEventType,
    AuditOutcome,
    AuditSeverity,
)


def record_action_event(
    event_type: AuditEventType,
    proposal_id: UUID,
    *,
    blocked: bool = False,
    simulated: bool = False,
) -> None:
    """Emit sanitized telemetry without changing action policy."""

    metadata = {}

    if type(proposal_id) is UUID:
        metadata["proposal_id"] = str(proposal_id)

    if simulated:
        metadata["simulated"] = True

    record_audit_event(
        event_type,
        AuditComponent.ACTION,
        (
            AuditOutcome.BLOCKED
            if blocked
            else AuditOutcome.SUCCESS
        ),
        severity=(
            AuditSeverity.WARNING
            if blocked
            else AuditSeverity.INFO
        ),
        metadata=metadata,
    )
