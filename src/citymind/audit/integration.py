"""Shared audit integration helpers for runtime operations."""

import logging
import time

from citymind.audit.context import (
    resolve_correlation_id,
)

from citymind.audit.logger import (
    emit_audit_event,
)

from citymind.audit.schemas import (
    AuditComponent,
    AuditEventType,
    AuditOutcome,
    AuditSeverity,
)

from citymind.audit.storage import (
    AuditStorageError,
)


_FALLBACK_LOGGER = logging.getLogger(
    "citymind.audit.health"
)


def start_timer() -> float:
    return time.monotonic()


def elapsed_ms(started_at: float) -> int:
    return max(
        0,
        int(
            (time.monotonic() - started_at)
            * 1000
        ),
    )


def record_audit_event(
    event_type: AuditEventType,
    component: AuditComponent,
    outcome: AuditOutcome,
    *,
    severity: AuditSeverity = AuditSeverity.INFO,
    correlation_id: str | None = None,
    metadata: dict | None = None,
) -> bool:
    """Record telemetry without masking runtime errors."""

    try:
        emit_audit_event(
            event_type,
            component,
            outcome,
            severity=severity,
            correlation_id=correlation_id,
            metadata=metadata,
        )

        return True

    except (AuditStorageError, OSError):
        # Never include exception details or raw metadata.
        _FALLBACK_LOGGER.error(
            "CITYMIND audit storage unavailable"
        )

        return False


def record_operation_failure(
    event_type: AuditEventType,
    component: AuditComponent,
    *,
    started_at: float,
    correlation_id: str,
    error_code: str = "operation_failed",
) -> bool:
    return record_audit_event(
        event_type,
        component,
        AuditOutcome.FAILURE,
        severity=AuditSeverity.ERROR,
        correlation_id=correlation_id,
        metadata={
            "duration_ms": elapsed_ms(started_at),
            "error_code": error_code,
        },
    )
