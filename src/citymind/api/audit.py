"""Payload-free API security audit events."""

from citymind.audit.integration import record_audit_event

from citymind.audit.schemas import (
    AuditEventType,
    AuditComponent,
    AuditOutcome,
)


def record_api_security_violation() -> None:

    record_audit_event(
        AuditEventType.SECURITY_VIOLATION,
        AuditComponent.SECURITY,
        AuditOutcome.BLOCKED,
    )
