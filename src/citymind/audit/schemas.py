"""Validated structured security audit events."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from uuid import UUID, uuid4


AUDIT_SCHEMA_VERSION = "1.0"


class AuditEventType(StrEnum):
    WORKFLOW_STARTED = "workflow.started"
    WORKFLOW_COMPLETED = "workflow.completed"
    WORKFLOW_FAILED = "workflow.failed"

    AGENT_STARTED = "agent.started"
    AGENT_COMPLETED = "agent.completed"
    AGENT_EXECUTION_RESULT = "agent.execution_result"
    AGENT_FAILED = "agent.failed"

    TOOL_STARTED = "tool.started"
    TOOL_COMPLETED = "tool.completed"
    TOOL_FAILED = "tool.failed"
    TOOL_BLOCKED = "tool.blocked"

    LLM_REQUEST = "llm.request"
    LLM_COMPLETED = "llm.completed"
    LLM_FAILED = "llm.failed"

    NETWORK_REQUEST = "network.request"
    NETWORK_COMPLETED = "network.completed"
    NETWORK_FAILED = "network.failed"
    NETWORK_BLOCKED = "network.blocked"
    NETWORK_RETRY = "network.retry"

    RUNTIME_LIMIT_EXCEEDED = "runtime.limit_exceeded"

    SECURITY_VIOLATION = "security.violation"

    ACTION_PROPOSED = "action.proposed"
    ACTION_APPROVED = "action.approved"
    ACTION_REJECTED = "action.rejected"
    ACTION_EXECUTED = "action.executed"
    ACTION_BLOCKED = "action.blocked"


class AuditSeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AuditOutcome(StrEnum):
    STARTED = "started"
    SUCCESS = "success"
    FAILURE = "failure"
    BLOCKED = "blocked"
    RETRY = "retry"


class AuditComponent(StrEnum):
    WORKFLOW = "workflow"
    AGENT = "agent"
    TOOL = "tool"
    LLM = "llm"
    NETWORK = "network"
    RUNTIME = "runtime"
    SECURITY = "security"
    ACTION = "action"


def new_identifier() -> str:
    return str(uuid4())


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def validate_identifier(value: str) -> None:
    if type(value) is not str:
        raise ValueError("Invalid audit identifier")

    try:
        parsed = UUID(value)
    except (ValueError, AttributeError):
        raise ValueError("Invalid audit identifier") from None

    if parsed.version != 4 or str(parsed) != value:
        raise ValueError("Invalid audit identifier")


@dataclass(frozen=True, slots=True)
class AuditEvent:
    """Immutable audit event envelope.

    Raw prompts, tool payloads and credentials must not
    be placed in this envelope.
    """

    event_type: AuditEventType
    component: AuditComponent
    outcome: AuditOutcome
    correlation_id: str

    severity: AuditSeverity = AuditSeverity.INFO

    event_id: str = field(
        default_factory=new_identifier
    )

    timestamp: str = field(
        default_factory=utc_timestamp
    )

    schema_version: str = field(
        default=AUDIT_SCHEMA_VERSION,
        init=False,
    )

    def __post_init__(self) -> None:
        if type(self.event_type) is not AuditEventType:
            raise ValueError("Invalid audit event type")

        if type(self.component) is not AuditComponent:
            raise ValueError("Invalid audit component")

        if type(self.outcome) is not AuditOutcome:
            raise ValueError("Invalid audit outcome")

        if type(self.severity) is not AuditSeverity:
            raise ValueError("Invalid audit severity")

        validate_identifier(self.event_id)
        validate_identifier(self.correlation_id)

        if type(self.timestamp) is not str:
            raise ValueError("Invalid audit timestamp")

        try:
            parsed = datetime.fromisoformat(
                self.timestamp
            )
        except ValueError:
            raise ValueError(
                "Invalid audit timestamp"
            ) from None

        if (
            parsed.tzinfo is None
            or parsed.utcoffset() != timezone.utc.utcoffset(None)
        ):
            raise ValueError(
                "Audit timestamp must use UTC"
            )

    def to_dict(self) -> dict:
        """Return a detached JSON-compatible envelope."""

        return {
            "schema_version": self.schema_version,
            "event_id": self.event_id,
            "timestamp": self.timestamp,
            "event_type": self.event_type.value,
            "component": self.component.value,
            "severity": self.severity.value,
            "outcome": self.outcome.value,
            "correlation_id": self.correlation_id,
        }
