"""Automation, run and notification schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import EmailStr, Field, field_validator, model_validator

from app.models.enums import (
    AUTOMATION_CONTRACT,
    AutomationAction,
    AutomationKey,
    AutomationTrigger,
    NotificationStatus,
    RunStatus,
)
from app.schemas.common import BaseSchema
from app.schemas.validators import blank_to_none


class AutomationCreate(BaseSchema):
    key: AutomationKey
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=255)
    trigger: AutomationTrigger
    action_type: AutomationAction
    config: dict[str, Any] = Field(default_factory=dict)
    is_enabled: bool = True

    _blank_description = field_validator("description", mode="before")(
        blank_to_none
    )

    @model_validator(mode="after")
    def contract_matches_key(self) -> AutomationCreate:
        expected_trigger, expected_action = AUTOMATION_CONTRACT[self.key]
        if self.trigger is not expected_trigger:
            raise ValueError(
                f"{self.key.value} must use trigger {expected_trigger.value}."
            )
        if self.action_type is not expected_action:
            raise ValueError(
                f"{self.key.value} must use action_type {expected_action.value}."
            )
        return self


class AutomationUpdate(BaseSchema):
    is_enabled: bool | None = None
    config: dict[str, Any] | None = None


class AutomationLastRun(BaseSchema):
    status: RunStatus
    at: datetime


class AutomationRunCounts(BaseSchema):
    succeeded: int = Field(default=0, ge=0)
    failed: int = Field(default=0, ge=0)
    skipped: int = Field(default=0, ge=0)


class AutomationRead(BaseSchema):
    id: UUID
    key: AutomationKey
    name: str
    description: str | None
    trigger: AutomationTrigger
    action_type: AutomationAction
    config: dict[str, Any]
    is_enabled: bool
    last_run: AutomationLastRun | None = None
    runs_last_24h: AutomationRunCounts = Field(default_factory=AutomationRunCounts)
    updated_at: datetime


class AutomationRunRead(BaseSchema):
    id: UUID
    automation_id: UUID
    automation_name: str | None = None
    lead_id: UUID | None = None
    lead_name: str | None = None
    trigger: AutomationTrigger
    status: RunStatus
    attempt_count: int = Field(default=0, ge=0, le=3)
    skip_reason: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime


class NotificationRead(BaseSchema):
    id: UUID
    lead_id: UUID | None = None
    automation_run_id: UUID | None = None
    channel: Literal["email"] = "email"
    recipient: EmailStr
    subject: str | None = None
    status: NotificationStatus
    provider: str | None = None
    error_message: str | None = None
    sent_at: datetime | None = None
    created_at: datetime
