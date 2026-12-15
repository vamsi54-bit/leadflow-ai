"""Organization profile rules."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import FieldValidationError
from app.models.organization import Organization
from app.schemas.organization import (
    OrganizationDetailRead,
    OrganizationRead,
    OrganizationUpdate,
)


def public_form_url(settings: Settings, organization: Organization) -> str:
    return f"{settings.frontend_origin}/enquiry/{organization.public_form_key}"


def to_organization_detail(
    organization: Organization, settings: Settings
) -> OrganizationDetailRead:
    return OrganizationDetailRead(
        **OrganizationRead.model_validate(organization).model_dump(),
        public_form_url=public_form_url(settings, organization),
    )


def update_organization(
    db: Session, organization: Organization, payload: OrganizationUpdate
) -> Organization:
    fields = payload.model_fields_set
    if "name" in fields:
        if payload.name is None:
            raise FieldValidationError(
                details=[
                    {
                        "field": "name",
                        "issue": "Organization name cannot be empty.",
                        "type": "value_error",
                    }
                ]
            )
        organization.name = payload.name
    if "display_name" in fields:
        organization.display_name = payload.display_name
    if "timezone" in fields:
        if payload.timezone is None:
            raise FieldValidationError(
                details=[
                    {
                        "field": "timezone",
                        "issue": "Timezone cannot be null.",
                        "type": "value_error",
                    }
                ]
            )
        organization.timezone = payload.timezone
    if "notify_email" in fields:
        organization.notify_email = (
            str(payload.notify_email) if payload.notify_email is not None else None
        )

    db.commit()
    db.refresh(organization)
    return organization


__all__ = [
    "public_form_url",
    "to_organization_detail",
    "update_organization",
]
