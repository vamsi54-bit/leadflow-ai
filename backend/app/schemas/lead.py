"""Lead request and response schemas."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import EmailStr, Field, field_validator, model_validator

from app.models.enums import ContactMethod, LeadPriority, LeadSource, LeadStatus
from app.schemas.activity import ActivityRead
from app.schemas.common import BaseSchema
from app.schemas.validators import (
    blank_to_none,
    normalise_email,
    normalise_optional_text,
    normalise_phone,
)


class LeadFields(BaseSchema):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, pattern=r"^[+\d][\d\s()-]{6,19}$")
    course_interest: str | None = Field(default=None, max_length=120)
    preferred_contact_method: ContactMethod | None = None
    message: str | None = Field(default=None, max_length=2000)
    source: LeadSource = LeadSource.WEBSITE_FORM
    priority: LeadPriority = LeadPriority.MEDIUM

    _blank_text = field_validator(
        "email", "course_interest", "message", mode="before"
    )(normalise_optional_text)
    _normalise_phone = field_validator("phone", mode="before")(normalise_phone)
    _blank_contact_method = field_validator("preferred_contact_method", mode="before")(
        blank_to_none
    )
    _normalise_email = field_validator("email", mode="before")(normalise_email)


class LeadCreate(LeadFields):
    owner_id: UUID | None = None

    @model_validator(mode="after")
    def require_email_or_phone(self) -> LeadCreate:
        if not self.email and not self.phone:
            raise ValueError("Provide an email address or a phone number.")
        return self


class LeadUpdate(BaseSchema):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, pattern=r"^[+\d][\d\s()-]{6,19}$")
    course_interest: str | None = Field(default=None, max_length=120)
    preferred_contact_method: ContactMethod | None = None
    message: str | None = Field(default=None, max_length=2000)
    status: LeadStatus | None = None
    priority: LeadPriority | None = None
    owner_id: UUID | None = None

    _blank_text = field_validator(
        "email", "course_interest", "message", mode="before"
    )(normalise_optional_text)
    _normalise_phone = field_validator("phone", mode="before")(normalise_phone)
    _blank_contact_method = field_validator("preferred_contact_method", mode="before")(
        blank_to_none
    )
    _normalise_email = field_validator("email", mode="before")(normalise_email)

    @model_validator(mode="after")
    def keep_at_least_one_contact(self) -> LeadUpdate:
        if (
            "email" in self.model_fields_set
            and "phone" in self.model_fields_set
            and not self.email
            and not self.phone
        ):
            raise ValueError("A lead must keep an email address or a phone number.")
        return self


class LeadRead(LeadFields):
    id: UUID
    status: LeadStatus
    owner_id: UUID | None
    owner_name: str | None = None
    enquiry_count: int = Field(ge=1)
    next_follow_up_at: datetime | None = None
    last_contacted_at: datetime | None
    last_activity_at: datetime
    converted_at: datetime | None
    created_at: datetime
    updated_at: datetime


class LeadCounts(BaseSchema):
    notes: int = Field(default=0, ge=0)
    follow_ups_pending: int = Field(default=0, ge=0)
    follow_ups_completed: int = Field(default=0, ge=0)
    ai_suggestions: int = Field(default=0, ge=0)


class LeadDetailRead(LeadRead):
    counts: LeadCounts = Field(default_factory=LeadCounts)
    recent_activity: list[ActivityRead] = Field(default_factory=list)


class BulkLeadAction(StrEnum):
    ARCHIVE = "archive"
    RESTORE = "restore"
    SET_STATUS = "set_status"
    SET_PRIORITY = "set_priority"
    ASSIGN = "assign"


class BulkLeadUpdate(BaseSchema):
    ids: list[UUID] = Field(min_length=1, max_length=100)
    action: BulkLeadAction
    value: str | None = None

    @model_validator(mode="after")
    def validate_action_value(self) -> BulkLeadUpdate:
        target_actions = {
            BulkLeadAction.SET_STATUS,
            BulkLeadAction.SET_PRIORITY,
            BulkLeadAction.ASSIGN,
        }
        if self.action in target_actions and not self.value:
            raise ValueError(f"Action '{self.action.value}' requires a value.")
        if self.action in {BulkLeadAction.ARCHIVE, BulkLeadAction.RESTORE} and self.value:
            raise ValueError(f"Action '{self.action.value}' does not accept a value.")
        if self.action is BulkLeadAction.SET_STATUS:
            allowed = {status.value for status in LeadStatus}
            if self.value not in allowed:
                raise ValueError("value must be a valid lead status.")
        if self.action is BulkLeadAction.SET_PRIORITY:
            allowed = {priority.value for priority in LeadPriority}
            if self.value not in allowed:
                raise ValueError("value must be a valid lead priority.")
        if self.action is BulkLeadAction.ASSIGN:
            try:
                UUID(str(self.value))
            except ValueError as exc:
                raise ValueError("value must be a user id.") from exc
        return self


class BulkSkipped(BaseSchema):
    id: UUID
    reason: str


class BulkResult(BaseSchema):
    updated: int = Field(ge=0)
    skipped: list[BulkSkipped] = Field(default_factory=list)
