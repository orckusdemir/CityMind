"""Secure instrumentation for network and LLM operations."""

from functools import wraps

from citymind.audit.context import (
    active_audit_correlation,
    resolve_operation_correlation_id,
)
from citymind.audit.integration import (
    start_timer,
    elapsed_ms,
    record_audit_event,
)
from citymind.audit.schemas import (
    AuditComponent,
    AuditEventType,
    AuditOutcome,
    AuditSeverity,
)
from citymind.network.errors import (
    NetworkSecurityError,
    URLPolicyViolation,
)
from citymind.network.rate_limiter import (
    RateLimitExceeded,
)
from citymind.runtime.errors import (
    RuntimeLimitExceeded,
)
from citymind.llm.errors import (
    LLMTimeoutError,
    LLMRateLimitError,
)

def instrument_operation(
    component: AuditComponent,
    *,
    provider: str | None = None,
    method: str | None = None,
):
    """Instrument operations without recording payloads."""

    if component not in (
        AuditComponent.NETWORK,
        AuditComponent.LLM,
    ):
        raise ValueError("Unsupported audit component")

    def decorate(function):

        @wraps(function)
        def wrapper(*args, **kwargs):
            correlation_id = (
                resolve_operation_correlation_id()
            )

            token = active_audit_correlation.set(
                correlation_id
            )

            started_at = start_timer()
            metadata = {}

            resolved_provider = provider

            if (
                resolved_provider is None
                and component == AuditComponent.NETWORK
                and args
            ):
                candidate = getattr(
                    args[0],
                    "_provider",
                    None,
                )

                if type(candidate) is str and candidate in (
                    "openaq",
                    "open_meteo",
                    "izmir_municipality",
                    "vienna_municipality",
                    "catalonia_xvpca",
                    "groq",
                ):
                    resolved_provider = candidate

            if resolved_provider is not None:
                metadata["provider"] = resolved_provider

            if method is not None:
                metadata["method"] = method

            record_audit_event(
                AuditEventType(
                    f"{component.value}.request"
                ),
                component,
                AuditOutcome.STARTED,
                correlation_id=correlation_id,
                metadata=metadata,
            )

            try:
                if component == AuditComponent.LLM:
                    from citymind.llm.usage_context import (
                        capture_generation_usage,
                    )
                    from citymind.observability.tracing import (
                        trace_operation,
                    )

                    with capture_generation_usage() as usage:
                        with trace_operation(
                            component="llm",
                            correlation_id=correlation_id,
                            metadata=metadata,
                        ):
                            try:
                                result = function(
                                    *args, **kwargs
                                )
                            finally:
                                metadata.update(usage)

                else:
                    result = function(*args, **kwargs)

                metadata["duration_ms"] = elapsed_ms(
                    started_at
                )

                outcome = AuditOutcome.SUCCESS
                severity = AuditSeverity.INFO
                suffix = "completed"

                if component == AuditComponent.NETWORK:
                    status_code = getattr(
                        result,
                        "status_code",
                        None,
                    )

                    if type(status_code) is int:
                        metadata["status_code"] = status_code

                        if not 200 <= status_code < 300:
                            outcome = AuditOutcome.FAILURE
                            severity = AuditSeverity.ERROR
                            suffix = "failed"

                record_audit_event(
                    AuditEventType(
                        f"{component.value}.{suffix}"
                    ),
                    component,
                    outcome,
                    severity=severity,
                    correlation_id=correlation_id,
                    metadata=metadata,
                )

                return result

            except BaseException as exc:
                metadata["duration_ms"] = elapsed_ms(
                    started_at
                )

                if isinstance(
                    exc,
                    (RuntimeLimitExceeded, NetworkSecurityError),
                ):
                    metadata["error_code"] = exc.code

                elif isinstance(
                    exc,
                    (RateLimitExceeded, LLMRateLimitError),
                ):
                    metadata["error_code"] = (
                        "rate_limit_exceeded"
                    )

                elif isinstance(
                    exc,
                    (TimeoutError, LLMTimeoutError),
                ):
                    metadata["error_code"] = "timeout"

                else:
                    metadata["error_code"] = (
                        "operation_failed"
                    )

                blocked = (
                    component == AuditComponent.NETWORK
                    and isinstance(
                        exc,
                        (
                            URLPolicyViolation,
                            RuntimeLimitExceeded,
                            RateLimitExceeded,
                        ),
                    )
                )

                record_audit_event(
                    AuditEventType(
                        f"{component.value}."
                        + ("blocked" if blocked else "failed")
                    ),
                    component,
                    (
                        AuditOutcome.BLOCKED
                        if blocked
                        else AuditOutcome.FAILURE
                    ),
                    severity=(
                        AuditSeverity.WARNING
                        if blocked
                        else AuditSeverity.ERROR
                    ),
                    correlation_id=correlation_id,
                    metadata=metadata,
                )

                raise

            finally:
                active_audit_correlation.reset(token)

        return wrapper

    return decorate
