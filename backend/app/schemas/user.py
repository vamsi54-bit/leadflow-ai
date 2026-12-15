"""User request and response schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import EmailStr, Field, field_validator

from app.models.enums import UserRole
from app.schemas.common import BaseSchema
from app.schemas.organization import OrganizationRead
from app.schemas.validators import normalise_email, validate_password


class UserCreate(BaseSchema):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128, repr=False)

    _normalise_email = field_validator("email", mode="before")(normalise_email)
    _validate_password = field_validator("password")(validate_password)


class UserUpdate(BaseSchema):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    email: EmailStr | None = None
    is_active: bool | None = None

    _normalise_email = field_validator("email", mode="before")(normalise_email)


class UserRead(BaseSchema):
    id: UUID
    name: str
    email: EmailStr
    role: UserRole
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime


class UserWithOrganization(UserRead):
    organization: OrganizationRead


class OwnerRead(BaseSchema):
    """The minimal active-member shape used to populate owner pickers."""

    id: UUID
    name: str
    email: EmailStr
    role: UserRole
