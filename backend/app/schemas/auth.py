"""Authentication request and response contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import EmailStr, Field, field_validator

from app.models.enums import UserRole
from app.schemas.common import BaseSchema
from app.schemas.organization import OrganizationRead
from app.schemas.validators import normalise_email, validate_password


class RegisterRequest(BaseSchema):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128, repr=False)
    organization_name: str = Field(min_length=1, max_length=120)

    _normalise_email = field_validator("email", mode="before")(normalise_email)
    _validate_password = field_validator("password")(validate_password)


class LoginRequest(BaseSchema):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128, repr=False)

    _normalise_email = field_validator("email", mode="before")(normalise_email)


class RefreshRequest(BaseSchema):
    refresh_token: str = Field(min_length=20, max_length=512)


class LogoutRequest(BaseSchema):
    refresh_token: str | None = Field(default=None, min_length=20, max_length=512)
    all_devices: bool = False


class PasswordForgotRequest(BaseSchema):
    email: EmailStr

    _normalise_email = field_validator("email", mode="before")(normalise_email)


class PasswordResetRequest(BaseSchema):
    token: str = Field(min_length=20, max_length=512)
    password: str = Field(min_length=10, max_length=128, repr=False)

    _validate_password = field_validator("password")(validate_password)


class ProfileUpdate(BaseSchema):
    name: str | None = Field(default=None, min_length=1, max_length=120)


class AuthUser(BaseSchema):
    id: UUID
    name: str
    email: EmailStr
    role: UserRole
    organization: OrganizationRead
    last_login_at: datetime | None


class TokenPair(BaseSchema):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(ge=1)


class AuthSessionResponse(TokenPair):
    user: AuthUser


__all__ = [
    "AuthSessionResponse",
    "AuthUser",
    "LoginRequest",
    "LogoutRequest",
    "PasswordForgotRequest",
    "PasswordResetRequest",
    "ProfileUpdate",
    "RefreshRequest",
    "RegisterRequest",
    "TokenPair",
]
