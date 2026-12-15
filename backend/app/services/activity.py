"""Shared activity-record helper.

Phase 5 keeps its own private helper inside ``services/leads.py``. Phase 6
follow-ups and the automation engine also need to append audit rows, including
rows whose actor is the system or an automation rather than a human user.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.enums import ActivityType, ActorType
from app.models.user import User

ACTOR_LABELS = {
    ActorType.USER: "User",
    ActorType.SYSTEM: "System",
    ActorType.AUTOMATION: "Automation",
    ActorType.AI: "AI",
}


def record_activity(
    db: Session,
    *,
    organization_id: UUID,
    lead_id: UUID | None,
    activity_type: ActivityType,
    summary: str,
    actor_type: ActorType = ActorType.USER,
    actor_user: User | None = None,
    actor_label: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> Activity:
    """Append one audit activity.

    The caller owns the transaction. This helper only stages the row, so a
    follow-up transition and its audit entry commit or roll back together.
    """

    label = actor_label
    if label is None and actor_user is not None and actor_type is ActorType.USER:
        label = actor_user.name
    if label is None:
        label = ACTOR_LABELS[actor_type]

    activity = Activity(
        organization_id=organization_id,
        lead_id=lead_id,
        actor_type=actor_type.value,
        actor_user_id=(
            actor_user.id
            if actor_user is not None and actor_type is ActorType.USER
            else None
        ),
        actor_label=label,
        type=activity_type.value,
        summary=summary,
        metadata_=metadata,
    )
    db.add(activity)
    return activity


__all__ = ["record_activity"]
