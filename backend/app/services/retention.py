"""Configurable data-retention cleanup.

The scheduler calls this on every tick. Each statement is a set-based DELETE so
the work stays cheap on the free tier; the job is isolated from the rest of the
tick by ``_safe_job`` in the engine.

Policies implemented here match ``docs/DATABASE_SCHEMA.md``:

* soft-deleted leads are purged after 30 days (configurable);
* revoked/expired sessions are deleted 30 days after they become invalid;
* activities are kept for 24 months;
* notifications, automation runs and AI suggestions are kept for 12 months;
* expired password-reset tokens are kept for 7 days for audit/debugging;
* expired client idempotency records are removed as soon as they age out.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, or_
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.types import utcnow
from app.models.activity import Activity
from app.models.ai import AISuggestion
from app.models.auth import PasswordResetToken, UserSession
from app.models.automation import AutomationRun
from app.models.idempotency import IdempotencyKey
from app.models.lead import Lead
from app.models.notification import Notification


@dataclass(frozen=True)
class RetentionResult:
    leads: int = 0
    sessions: int = 0
    password_reset_tokens: int = 0
    activities: int = 0
    notifications: int = 0
    automation_runs: int = 0
    ai_suggestions: int = 0
    idempotency_keys: int = 0

    @property
    def total(self) -> int:
        return (
            self.leads
            + self.sessions
            + self.password_reset_tokens
            + self.activities
            + self.notifications
            + self.automation_runs
            + self.ai_suggestions
            + self.idempotency_keys
        )


def _count(result: object) -> int:
    rowcount = getattr(result, "rowcount", 0)
    return int(rowcount or 0)


def purge_expired_records(
    db: Session,
    settings: Settings,
    *,
    now: datetime | None = None,
) -> RetentionResult:
    """Delete records whose configured retention window has elapsed."""

    if not settings.data_retention_enabled:
        return RetentionResult()

    moment = now or utcnow()
    lead_cutoff = moment - timedelta(
        days=settings.lead_soft_delete_retention_days
    )
    session_cutoff = moment - timedelta(days=settings.session_retention_days)
    activity_cutoff = moment - timedelta(
        days=settings.activity_retention_days
    )
    notification_cutoff = moment - timedelta(
        days=settings.notification_retention_days
    )
    run_cutoff = moment - timedelta(
        days=settings.automation_run_retention_days
    )
    ai_cutoff = moment - timedelta(days=settings.ai_suggestion_retention_days)
    reset_cutoff = moment - timedelta(
        days=settings.password_reset_token_retention_days
    )

    leads = _count(
        db.execute(
            delete(Lead).where(
                Lead.deleted_at.is_not(None),
                Lead.deleted_at < lead_cutoff,
            )
        )
    )
    sessions = _count(
        db.execute(
            delete(UserSession).where(
                or_(
                    UserSession.expires_at < session_cutoff,
                    (
                        UserSession.revoked_at.is_not(None)
                        & (UserSession.revoked_at < session_cutoff)
                    ),
                )
            )
        )
    )
    reset_tokens = _count(
        db.execute(
            delete(PasswordResetToken).where(
                or_(
                    PasswordResetToken.expires_at < reset_cutoff,
                    (
                        PasswordResetToken.used_at.is_not(None)
                        & (PasswordResetToken.used_at < reset_cutoff)
                    ),
                )
            )
        )
    )
    activities = _count(
        db.execute(
            delete(Activity).where(Activity.created_at < activity_cutoff)
        )
    )
    notifications = _count(
        db.execute(
            delete(Notification).where(
                Notification.created_at < notification_cutoff
            )
        )
    )
    runs = _count(
        db.execute(
            delete(AutomationRun).where(
                AutomationRun.created_at < run_cutoff,
                AutomationRun.status.in_(
                    ["succeeded", "failed", "skipped"]
                ),
            )
        )
    )
    suggestions = _count(
        db.execute(
            delete(AISuggestion).where(AISuggestion.created_at < ai_cutoff)
        )
    )
    idempotency = _count(
        db.execute(
            delete(IdempotencyKey).where(IdempotencyKey.expires_at < moment)
        )
    )

    db.commit()
    return RetentionResult(
        leads=leads,
        sessions=sessions,
        password_reset_tokens=reset_tokens,
        activities=activities,
        notifications=notifications,
        automation_runs=runs,
        ai_suggestions=suggestions,
        idempotency_keys=idempotency,
    )


__all__ = ["RetentionResult", "purge_expired_records"]
