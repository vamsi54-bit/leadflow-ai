"""Follow-up schemas."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import Field, field_validator

from app.models.enums import FollowUpStatus
from app.schemas.common import BaseSchema, Page
from app.schemas.validators import ensure_utc, normalise_optional_text


class FollowUpScope(StrEnum):
    TODAY = "today"
    OVERDUE = "overdue"
    UPCOMING = "upcoming"
    COMPLETED = "completed"
    ALL = "all"


class FollowUpCreate(BaseSchema):
    lead_id: UUID
    due_at: datetime
    notes: str | None = Field(default=None, max_length=1000)
    assigned_to: UUID | None = None

    _blank_notes = field_validator("notes", mode="before")(normalise_optional_text)
    _utc_due_at = field_validator("due_at")(ensure_utc)


class FollowUpUpdate(BaseSchema):
    due_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=1000)
    assigned_to: UUID | None = None

    _blank_notes = field_validator("notes", mode="before")(normalise_optional_text)
    _utc_due_at = field_validator("due_at")(ensure_utc)


class FollowUpReopen(BaseSchema):
    due_at: datetime | None = None

    _utc_due_at = field_validator("due_at")(ensure_utc)


class FollowUpRead(BaseSchema):
    id: UUID
    lead_id: UUID
    lead_name: str | None = None
    assigned_to: UUID | None
    assigned_to_name: str | None = None
    notes: str | None
    due_at: datetime
    status: FollowUpStatus
    is_overdue: bool = False
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class FollowUpCounts(BaseSchema):
    today: int = Field(default=0, ge=0)
    overdue: int = Field(default=0, ge=0)
    upcoming: int = Field(default=0, ge=0)
    completed: int = Field(default=0, ge=0)


class FollowUpListRead(Page[FollowUpRead]):
    counts: FollowUpCounts = Field(default_factory=FollowUpCounts)
