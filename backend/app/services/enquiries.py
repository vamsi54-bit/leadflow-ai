"""Public enquiry intake.

The public form is the only unauthenticated write path. It resolves the
workspace from the unguessable ``public_form_key``, never accepts an
organization id, and responds with a reference that is not derived from any
stored identifier.
"""

from __future__ import annotations

import secrets
from datetime import timedelta
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.database.types import utcnow
from app.models.activity import Activity
from app.models.automation import Automation
from app.models.enums import ActivityType, ActorType, LeadPriority, LeadSource, LeadStatus
from app.models.lead import Lead
from app.models.organization import Organization
from app.schemas.public import EnquiryCreate, EnquiryResult, PublicFormInfo, PublicOrganization
from app.services.automations import (
    enqueue_lead_created_runs,
    provision_default_automations,
)

PUBLIC_INTRO = (
    "Tell us what you are preparing for and a counsellor will call you back "
    "within one working day."
)
DUPLICATE_WINDOW_DAYS = 90
COURSE_SUGGESTIONS = [
    "JEE",
    "NEET",
    "IELTS",
    "Foundation",
    "General enquiry",
]


def _reference() -> str:
    """Return a short, non-guessable receipt reference."""

    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "LF-" + "".join(secrets.choice(alphabet) for _ in range(6))


def organization_for_form(db: Session, form_key: str) -> Organization:
    """Resolve the workspace from the unguessable public form key."""

    organization = db.scalar(
        select(Organization).where(Organization.public_form_key == form_key)
    )
    if organization is None:
        raise NotFoundError("This enquiry form is not available.")
    return organization


def form_info(db: Session, form_key: str) -> PublicFormInfo:
    organization = organization_for_form(db, form_key)
    return PublicFormInfo(
        organization=PublicOrganization(
            display_name=organization.display_name or organization.name
        ),
        course_suggestions=COURSE_SUGGESTIONS,
        intro=PUBLIC_INTRO,
    )


def _activity(
    db: Session,
    *,
    organization_id: UUID,
    lead_id: UUID,
    activity_type: ActivityType,
    summary: str,
    metadata: dict[str, object] | None = None,
) -> None:
    db.add(
        Activity(
            organization_id=organization_id,
            lead_id=lead_id,
            actor_type=ActorType.SYSTEM.value,
            actor_user_id=None,
            actor_label="Public form",
            type=activity_type.value,
            summary=summary,
            metadata_=metadata,
        )
    )


def _duplicate(
    db: Session,
    organization_id: UUID,
    *,
    email: str | None,
    phone: str | None,
) -> Lead | None:
    if not email and not phone:
        return None
    conditions = []
    if email:
        conditions.append(func.lower(Lead.email) == email.lower())
    if phone:
        conditions.append(Lead.phone == phone)
    cutoff = utcnow() - timedelta(days=DUPLICATE_WINDOW_DAYS)
    return db.scalar(
        select(Lead)
        .where(
            Lead.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            Lead.created_at >= cutoff,
            or_(*conditions),
        )
        .order_by(Lead.created_at.desc())
        .limit(1)
    )


def submit(db: Session, form_key: str, payload: EnquiryCreate) -> EnquiryResult:
    """Create or merge an enquiry and return a receipt.

    A filled honeypot returns a plausible receipt without writing anything, so
    automated submissions receive no signal that they were detected.
    """

    organization = organization_for_form(db, form_key)
    received_at = utcnow()

    if payload.honeypot:
        return EnquiryResult(
            reference=_reference(), received_at=received_at, duplicate=False
        )

    email = str(payload.email) if payload.email else None
    phone = payload.phone
    message = payload.message
    course_interest = payload.course_interest
    contact_method = (
        payload.preferred_contact_method.value
        if payload.preferred_contact_method
        else None
    )

    existing = _duplicate(db, organization.id, email=email, phone=phone)
    if existing is not None:
        existing.enquiry_count = existing.enquiry_count + 1
        existing.last_activity_at = received_at
        # Public callers are unauthenticated: a duplicate must never be able
        # to rewrite the stored lead's message, course interest or any other
        # contact field. The new content is preserved in the activity trail
        # for a human to review, and only the counters change.
        _activity(
            db,
            organization_id=organization.id,
            lead_id=existing.id,
            activity_type=ActivityType.DUPLICATE_ENQUIRY,
            summary="Duplicate enquiry received from the public form.",
            metadata={
                "source": LeadSource.WEBSITE_FORM.value,
                "message": message,
                "course_interest": course_interest,
            },
        )
        db.commit()
        return EnquiryResult(
            reference=_reference(), received_at=received_at, duplicate=True
        )

    provisioned = db.scalar(
        select(func.count())
        .select_from(Automation)
        .where(Automation.organization_id == organization.id)
    )
    if not provisioned:
        provision_default_automations(db, organization.id)
    lead = Lead(
        organization_id=organization.id,
        name=payload.name,
        email=email,
        phone=phone,
        course_interest=course_interest,
        preferred_contact_method=contact_method,
        message=message,
        source=LeadSource.WEBSITE_FORM.value,
        status=LeadStatus.NEW.value,
        priority=LeadPriority.MEDIUM.value,
        owner_id=None,
        enquiry_count=1,
        last_activity_at=received_at,
    )
    db.add(lead)
    db.flush()

    _activity(
        db,
        organization_id=organization.id,
        lead_id=lead.id,
        activity_type=ActivityType.LEAD_CREATED,
        summary="Enquiry received from the public form.",
        metadata={"source": LeadSource.WEBSITE_FORM.value},
    )
    enqueue_lead_created_runs(db, organization.id, lead.id)
    db.commit()

    return EnquiryResult(
        reference=_reference(), received_at=received_at, duplicate=False
    )


__all__ = [
    "COURSE_SUGGESTIONS",
    "PUBLIC_INTRO",
    "form_info",
    "organization_for_form",
    "submit",
]
