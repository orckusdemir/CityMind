"""Typed schemas for human-approved CITYMIND actions."""

from enum import StrEnum


class ActionType(StrEnum):
    REQUEST_HUMAN_REVIEW = "request_human_review"
    REQUEST_ADDITIONAL_DATA = "request_additional_data"


class ActionStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    EXECUTED = "executed"
    BLOCKED = "blocked"
    FAILED = "failed"


from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, AwareDatetime
from pydantic import field_validator, model_validator


class ActionProposal(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
    )

    proposal_id: UUID
    action_type: ActionType
    incident_id: int = Field(ge=1, le=2**63 - 1)
    reason: str = Field(min_length=1, max_length=1000)
    created_at: AwareDatetime
    expires_at: AwareDatetime

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Empty action reason")
        return value.strip()

    @model_validator(mode="after")
    def validate_expiration(self):
        if self.expires_at <= self.created_at:
            raise ValueError("Invalid proposal expiration")
        return self


class ApprovalDecision(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"


class HumanApproval(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
    )

    proposal_id: UUID
    decision: ApprovalDecision
    operator_id: str = Field(min_length=1, max_length=128)
    decided_at: AwareDatetime

    @field_validator("operator_id")
    @classmethod
    def validate_operator_id(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Empty operator ID")
        return value.strip()
