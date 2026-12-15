"""Demo workspace reset.

Only an owner of an organization flagged ``is_demo`` may call this. The reset
is deliberately destructive but scoped: leads (and everything cascading from
them), activity records, automation runs and delivery records are removed; the
workspace, its users, automations configuration and profile are kept.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError
from app.database.types import utcnow
from app.models.activity import Activity
from app.models.automation import AutomationRun
from app.models.follow_up import FollowUp
from app.models.lead import Lead
from app.models.notification import Notification
from app.models.organization import Organization
from app.schemas.demo import DemoResetResult


def reset(db: Session, organization_id: UUID) -> DemoResetResult:
    organization = db.get(Organization, organization_id)
    if organization is None or not organization.is_demo:
        raise ForbiddenError(
            "Demo reset is only available in the demo workspace."
        )

    follow_ups = int(
        db.scalar(
            select(func.count())
            .select_from(FollowUp)
            .where(FollowUp.organization_id == organization_id)
        )
        or 0
    )
    activities = int(
        db.scalar(
            select(func.count())
            .select_from(Activity)
            .where(Activity.organization_id == organization_id)
        )
        or 0
    )
    leads = int(
        db.scalar(
            select(func.count())
            .select_from(Lead)
            .where(Lead.organization_id == organization_id)
        )
        or 0
    )

    db.execute(
        delete(Notification).where(Notification.organization_id == organization_id)
    )
    db.execute(
        delete(AutomationRun).where(AutomationRun.organization_id == organization_id)
    )
    db.execute(delete(Activity).where(Activity.organization_id == organization_id))
    db.execute(delete(Lead).where(Lead.organization_id == organization_id))
    db.commit()

    return DemoResetResult(
        leads=leads,
        follow_ups=follow_ups,
        activities=activities,
        reset_at=utcnow(),
    )


__all__ = ["reset"]
