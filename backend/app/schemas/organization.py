"""Organization request and response schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import EmailStr, Field, field_validator

from app.schemas.common import BaseSchema
from app.schemas.validators import (
    blank_to_none,
    normalise_email,
    normalise_optional_text,
    validate_timezone,
)


class OrganizationCreate(BaseSchema):
    name: str = Field(min_length=1, max_length=120)
    display_name: str | None = Field(default=None, max_length=120)
    timezone: str = "Asia/Kolkata"
    notify_email: EmailStr | None = None

    _blank_display_name = field_validator("display_name", mode="before")(
        normalise_optional_text
    )
    _normalise_notify_email = field_validator("notify_email", mode="before")(
        normalise_email
    )
    _validate_timezone = field_validator("timezone")(validate_timezone)


class OrganizationUpdate(BaseSchema):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    display_name: str | None = Field(default=None, max_length=120)
    timezone: str | None = None
    notify_email: EmailStr | None = None

    _blank_display_name = field_validator("display_name", mode="before")(
        normalise_optional_text
    )
    _blank_email = field_validator("notify_email", mode="before")(blank_to_none)
    _normalise_notify_email = field_validator("notify_email", mode="before")(
        normalise_email
    )
    _validate_timezone = field_validator("timezone")(validate_timezone)


class OrganizationRead(BaseSchema):
    id: UUID
    name: str
    display_name: str | None
    slug: str
    timezone: str
    notify_email: EmailStr | None
    public_form_key: str
    is_demo: bool
    created_at: datetime
    updated_at: datetime


class OrganizationDetailRead(OrganizationRead):
    public_form_url: str
