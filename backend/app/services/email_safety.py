"""Outbound-email safety: suppression and additive daily caps."""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.rate_limit import RateLimiter, RateLimitRule
from app.models.email_suppression import EmailSuppression


def normalise_email(value: str) -> str:
    return value.strip().lower()


def is_suppressed(
    db: Session, organization_id: UUID, recipient: str
) -> bool:
    """Return true for a global or workspace-specific suppression."""

    email = normalise_email(recipient)
    found = db.scalar(
        select(EmailSuppression.id).where(
            EmailSuppression.email == email,
            or_(
                EmailSuppression.organization_id.is_(None),
                EmailSuppression.organization_id == organization_id,
            ),
        )
    )
    return found is not None


def suppress_email(
    db: Session,
    recipient: str,
    *,
    organization_id: UUID | None = None,
    reason: str = "manual",
) -> EmailSuppression:
    """Add a suppression idempotently. The caller commits."""

    email = normalise_email(recipient)
    scope = (
        EmailSuppression.organization_id.is_(None)
        if organization_id is None
        else EmailSuppression.organization_id == organization_id
    )
    existing = db.scalar(
        select(EmailSuppression).where(
            EmailSuppression.email == email, scope
        )
    )
    if existing is not None:
        return existing
    row = EmailSuppression(
        organization_id=organization_id,
        email=email,
        reason=reason[:40],
    )
    db.add(row)
    db.flush()
    return row


def email_send_rules(
    settings: Settings,
    *,
    organization_id: UUID,
    recipient: str,
) -> list[RateLimitRule]:
    """The three additive buckets that gate one real outbound email."""

    window = timedelta(days=1)
    return [
        RateLimitRule(
            bucket=(
                "email:recipient:"
                f"{RateLimiter.hash_identifier(normalise_email(recipient))}"
            ),
            limit=settings.email_rate_limit_per_recipient_per_day,
            window=window,
        ),
        RateLimitRule(
            bucket=f"email:workspace:{organization_id}",
            limit=settings.email_rate_limit_per_workspace_per_day,
            window=window,
        ),
        RateLimitRule(
            bucket="email:global",
            limit=settings.email_rate_limit_global_per_day,
            window=window,
        ),
    ]


__all__ = [
    "email_send_rules",
    "is_suppressed",
    "normalise_email",
    "suppress_email",
]
