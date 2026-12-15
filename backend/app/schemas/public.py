"""Unauthenticated public enquiry form contracts.

Responses deliberately contain no organization id, lead id or stored contact
details. The browser only receives what it needs to render the form and confirm
receipt.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import EmailStr, Field, field_validator, model_validator

from app.models.enums import ContactMethod
from app.schemas.common import BaseSchema
from app.schemas.validators import (
    blank_to_none,
    normalise_email,
    normalise_optional_text,
    normalise_phone,
)


class PublicOrganization(BaseSchema):
    display_name: str = Field(min_length=1, max_length=120)


class PublicFormInfo(BaseSchema):
    organization: PublicOrganization
    course_suggestions: list[str] = Field(default_factory=list)
    intro: str


class EnquiryCreate(BaseSchema):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, pattern=r"^[+\d][\d\s()-]{6,19}$")
    course_interest: str | None = Field(default=None, max_length=120)
    preferred_contact_method: ContactMethod | None = None
    message: str | None = Field(default=None, max_length=2000)
    honeypot: str | None = Field(default=None, max_length=200)

    _blank_text = field_validator(
        "email", "course_interest", "message", "honeypot", mode="before"
    )(normalise_optional_text)
    _normalise_phone = field_validator("phone", mode="before")(normalise_phone)
    _blank_contact_method = field_validator("preferred_contact_method", mode="before")(
        blank_to_none
    )
    _normalise_email = field_validator("email", mode="before")(normalise_email)

    @model_validator(mode="after")
    def require_email_or_phone(self) -> EnquiryCreate:
        if not self.email and not self.phone:
            raise ValueError("Provide an email address or a phone number.")
        return self


class EnquiryResult(BaseSchema):
    reference: str = Field(min_length=1, max_length=32)
    received_at: datetime
    duplicate: bool


__all__ = [
    "EnquiryCreate",
    "EnquiryResult",
    "PublicFormInfo",
    "PublicOrganization",
]
