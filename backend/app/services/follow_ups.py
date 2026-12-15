"""Follow-up lifecycle business rules.

All queries are scoped to the organization taken from the verified access
token. Follow-ups attached to a soft-deleted lead are treated as invisible.
"""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from math import ceil
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import and_, case, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errors import (
    DuplicatePendingFollowUpError,
    FieldValidationError,
    InvalidTransitionError,
    NotFoundError,
    UnsupportedFilterError,
)
from app.database.types import utcnow
from app.models.automation import AutomationRun
from app.models.enums import (
    ActivityType,
    AutomationTrigger,
    FollowUpStatus,
    LeadStatus,
    RunStatus,
)
from app.models.follow_up import FollowUp
from app.models.lead import Lead
from app.models.user import User
from app.schemas.follow_up import (
    FollowUpCounts,
    FollowUpCreate,
    FollowUpListRead,
    FollowUpRead,
    FollowUpReopen,
    FollowUpScope,
    FollowUpUpdate,
)
from app.services.activity import record_activity
from app.services.leads import get_lead

SORT_COLUMNS = {
    "due_at": FollowUp.due_at,
    "created_at": FollowUp.created_at,
    "completed_at": FollowUp.completed_at,
}


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def _duplicate_error(lead_id: UUID) -> DuplicatePendingFollowUpError:
    return DuplicatePendingFollowUpError(
        "This lead already has a pending follow-up. Reschedule it instead.",
        details=[
            {
                "field": "lead_id",
                "issue": "Only one pending follow-up is allowed per lead.",
                "type": "duplicate_pending_follow_up",
                "lead_id": str(lead_id),
            }
        ],
    )


def _field_error(field: str, issue: str) -> FieldValidationError:
    return FieldValidationError(
        details=[{"field": field, "issue": issue, "type": "value_error"}]
    )


def _validate_assignee(
    db: Session, organization_id: UUID, user_id: UUID | None
) -> User | None:
    if user_id is None:
        return None
    user = db.scalar(
        select(User).where(
            User.id == user_id,
            User.organization_id == organization_id,
            User.is_active.is_(True),
        )
    )
    if user is None:
        raise _field_error(
            "assigned_to", "Assignee must be an active member of this workspace."
        )
    return user


def _ensure_future(due_at: datetime, now: datetime, min_lead_minutes: int) -> None:
    earliest = now + timedelta(minutes=min_lead_minutes)
    if due_at < earliest:
        raise _field_error(
            "due_at",
            f"due_at must be at least {min_lead_minutes} minutes in the future.",
        )


def _has_other_pending(
    db: Session, organization_id: UUID, lead_id: UUID, *, exclude_id: UUID | None
) -> bool:
    conditions = [
        FollowUp.organization_id == organization_id,
        FollowUp.lead_id == lead_id,
        FollowUp.status == FollowUpStatus.PENDING.value,
    ]
    if exclude_id is not None:
        conditions.append(FollowUp.id != exclude_id)
    return db.scalar(select(FollowUp.id).where(*conditions).limit(1)) is not None


def _cancel_pending_reminders(
    db: Session, follow_up_id: UUID, now: datetime, reason: str
) -> None:
    """Obsolete reminder runs must not fire after a reschedule or close."""

    db.execute(
        update(AutomationRun)
        .where(
            AutomationRun.follow_up_id == follow_up_id,
            AutomationRun.trigger == AutomationTrigger.FOLLOW_UP_DUE.value,
            AutomationRun.status.in_(
                [RunStatus.QUEUED.value, RunStatus.FAILED.value]
            ),
        )
        .values(
            status=RunStatus.SKIPPED.value,
            skip_reason=reason,
            finished_at=now,
            scheduled_for=None,
        )
        .execution_options(synchronize_session=False)
    )


def to_follow_up_read(follow_up: FollowUp, *, now: datetime | None = None) -> FollowUpRead:
    moment = now or utcnow()
    status = FollowUpStatus(follow_up.status)
    return FollowUpRead(
        id=follow_up.id,
        lead_id=follow_up.lead_id,
        lead_name=follow_up.lead.name if follow_up.lead is not None else None,
        assigned_to=follow_up.assigned_to,
        assigned_to_name=(
            follow_up.assignee.name if follow_up.assignee is not None else None
        ),
        notes=follow_up.notes,
        due_at=follow_up.due_at,
        status=status,
        is_overdue=(
            status is FollowUpStatus.PENDING and follow_up.due_at < moment
        ),
        completed_at=follow_up.completed_at,
        created_at=follow_up.created_at,
        updated_at=follow_up.updated_at,
    )


def _load(db: Session, follow_up_id: UUID, organization_id: UUID) -> FollowUp:
    follow_up = db.scalar(
        select(FollowUp)
        .join(Lead, FollowUp.lead_id == Lead.id)
        .where(
            FollowUp.id == follow_up_id,
            FollowUp.organization_id == organization_id,
            Lead.deleted_at.is_(None),
        )
        .options(
            selectinload(FollowUp.lead),
            selectinload(FollowUp.assignee),
        )
    )
    if follow_up is None:
        raise NotFoundError("Follow-up not found.")
    return follow_up


def get_follow_up(db: Session, organization_id: UUID, follow_up_id: UUID) -> FollowUp:
    return _load(db, follow_up_id, organization_id)


def create_follow_up(
    db: Session,
    *,
    organization_id: UUID,
    actor: User,
    payload: FollowUpCreate,
    min_lead_minutes: int,
) -> FollowUp:
    lead = get_lead(db, organization_id, payload.lead_id)
    if LeadStatus(lead.status) is LeadStatus.ARCHIVED:
        raise _field_error(
            "lead_id", "A follow-up cannot be created for an archived lead."
        )

    now = utcnow()
    _ensure_future(payload.due_at, now, min_lead_minutes)

    if _has_other_pending(db, organization_id, lead.id, exclude_id=None):
        raise _duplicate_error(lead.id)

    assigned_to = (
        payload.assigned_to
        if "assigned_to" in payload.model_fields_set
        else actor.id
    )
    _validate_assignee(db, organization_id, assigned_to)

    follow_up = FollowUp(
        organization_id=organization_id,
        lead_id=lead.id,
        assigned_to=assigned_to,
        notes=payload.notes,
        due_at=payload.due_at,
        status=FollowUpStatus.PENDING.value,
        created_by=actor.id,
    )
    db.add(follow_up)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise _duplicate_error(lead.id) from exc

    record_activity(
        db,
        organization_id=organization_id,
        lead_id=lead.id,
        activity_type=ActivityType.FOLLOW_UP_SCHEDULED,
        summary=f"Follow-up scheduled for {payload.due_at.isoformat()}.",
        actor_user=actor,
        metadata={
            "follow_up_id": str(follow_up.id),
            "due_at": payload.due_at.isoformat(),
            "assigned_to": str(assigned_to) if assigned_to else None,
        },
    )
    lead.last_activity_at = now

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _duplicate_error(lead.id) from exc
    return _load(db, follow_up.id, organization_id)


def update_follow_up(
    db: Session,
    follow_up: FollowUp,
    payload: FollowUpUpdate,
    actor: User,
    *,
    min_lead_minutes: int,
) -> FollowUp:
    if FollowUpStatus(follow_up.status) is not FollowUpStatus.PENDING:
        raise InvalidTransitionError(
            "Only a pending follow-up can be updated.",
            details=[
                {
                    "field": "status",
                    "issue": "Only a pending follow-up can be updated.",
                    "type": "invalid_transition",
                }
            ],
        )

    fields = payload.model_fields_set
    if not fields:
        return follow_up

    now = utcnow()
    lead = db.get(Lead, follow_up.lead_id)
    changes: list[str] = []
    rescheduled = False
    old_due_at = follow_up.due_at

    if "due_at" in fields:
        if payload.due_at is None:
            raise _field_error("due_at", "due_at cannot be null.")
        _ensure_future(payload.due_at, now, min_lead_minutes)
        if payload.due_at != follow_up.due_at:
            follow_up.due_at = payload.due_at
            rescheduled = True
            changes.append("due_at")

    if "notes" in fields and payload.notes != follow_up.notes:
        follow_up.notes = payload.notes
        changes.append("notes")

    if "assigned_to" in fields and payload.assigned_to != follow_up.assigned_to:
        _validate_assignee(db, follow_up.organization_id, payload.assigned_to)
        follow_up.assigned_to = payload.assigned_to
        changes.append("assigned_to")

    if not changes:
        return follow_up

    if rescheduled:
        _cancel_pending_reminders(
            db, follow_up.id, now, reason="rescheduled"
        )
        record_activity(
            db,
            organization_id=follow_up.organization_id,
            lead_id=follow_up.lead_id,
            activity_type=ActivityType.FOLLOW_UP_RESCHEDULED,
            summary=f"Follow-up rescheduled to {follow_up.due_at.isoformat()}.",
            actor_user=actor,
            metadata={
                "follow_up_id": str(follow_up.id),
                "from": old_due_at.isoformat(),
                "to": follow_up.due_at.isoformat(),
            },
        )
    else:
        record_activity(
            db,
            organization_id=follow_up.organization_id,
            lead_id=follow_up.lead_id,
            activity_type=ActivityType.LEAD_UPDATED,
            summary="Follow-up updated.",
            actor_user=actor,
            metadata={"follow_up_id": str(follow_up.id), "fields": changes},
        )

    if lead is not None:
        lead.last_activity_at = now

    db.commit()
    return _load(db, follow_up.id, follow_up.organization_id)


def complete_follow_up(
    db: Session, follow_up: FollowUp, actor: User
) -> FollowUp:
    if FollowUpStatus(follow_up.status) is not FollowUpStatus.PENDING:
        raise InvalidTransitionError(
            "Only a pending follow-up can be completed.",
            details=[
                {
                    "field": "status",
                    "issue": "Only a pending follow-up can be completed.",
                    "type": "invalid_transition",
                }
            ],
        )

    now = utcnow()
    follow_up.status = FollowUpStatus.COMPLETED.value
    follow_up.completed_at = now
    _cancel_pending_reminders(db, follow_up.id, now, reason="completed")

    lead = db.get(Lead, follow_up.lead_id)
    if lead is not None:
        lead.last_contacted_at = now
        lead.last_activity_at = now

    record_activity(
        db,
        organization_id=follow_up.organization_id,
        lead_id=follow_up.lead_id,
        activity_type=ActivityType.FOLLOW_UP_COMPLETED,
        summary="Follow-up completed.",
        actor_user=actor,
        metadata={"follow_up_id": str(follow_up.id)},
    )
    db.commit()
    return _load(db, follow_up.id, follow_up.organization_id)


def cancel_follow_up(db: Session, follow_up: FollowUp, actor: User) -> FollowUp:
    if FollowUpStatus(follow_up.status) is not FollowUpStatus.PENDING:
        raise InvalidTransitionError(
            "Only a pending follow-up can be cancelled.",
            details=[
                {
                    "field": "status",
                    "issue": "Only a pending follow-up can be cancelled.",
                    "type": "invalid_transition",
                }
            ],
        )

    now = utcnow()
    follow_up.status = FollowUpStatus.CANCELLED.value
    follow_up.completed_at = None
    _cancel_pending_reminders(db, follow_up.id, now, reason="cancelled")

    lead = db.get(Lead, follow_up.lead_id)
    if lead is not None:
        lead.last_activity_at = now

    record_activity(
        db,
        organization_id=follow_up.organization_id,
        lead_id=follow_up.lead_id,
        activity_type=ActivityType.FOLLOW_UP_CANCELLED,
        summary="Follow-up cancelled.",
        actor_user=actor,
        metadata={"follow_up_id": str(follow_up.id)},
    )
    db.commit()
    return _load(db, follow_up.id, follow_up.organization_id)


def reopen_follow_up(
    db: Session,
    follow_up: FollowUp,
    actor: User,
    payload: FollowUpReopen,
    *,
    min_lead_minutes: int,
) -> FollowUp:
    if FollowUpStatus(follow_up.status) is not FollowUpStatus.COMPLETED:
        raise InvalidTransitionError(
            "Only a completed follow-up can be reopened.",
            details=[
                {
                    "field": "status",
                    "issue": "Only a completed follow-up can be reopened.",
                    "type": "invalid_transition",
                }
            ],
        )

    if _has_other_pending(
        db, follow_up.organization_id, follow_up.lead_id, exclude_id=follow_up.id
    ):
        raise _duplicate_error(follow_up.lead_id)

    now = utcnow()
    if payload.due_at is not None:
        _ensure_future(payload.due_at, now, min_lead_minutes)
        follow_up.due_at = payload.due_at
    follow_up.status = FollowUpStatus.PENDING.value
    follow_up.completed_at = None

    lead = db.get(Lead, follow_up.lead_id)
    if lead is not None:
        lead.last_activity_at = now

    record_activity(
        db,
        organization_id=follow_up.organization_id,
        lead_id=follow_up.lead_id,
        activity_type=ActivityType.FOLLOW_UP_RESCHEDULED,
        summary=f"Follow-up reopened for {follow_up.due_at.isoformat()}.",
        actor_user=actor,
        metadata={
            "follow_up_id": str(follow_up.id),
            "due_at": follow_up.due_at.isoformat(),
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _duplicate_error(follow_up.lead_id) from exc
    return _load(db, follow_up.id, follow_up.organization_id)


def _sort_expression(sort: str | None) -> tuple[Any, str]:
    raw = sort or "due_at:asc"
    parts = raw.split(":")
    field = parts[0].strip()
    if len(parts) > 2 or not field:
        raise UnsupportedFilterError("Unknown sort value.")
    direction = (
        parts[1].strip().lower()
        if len(parts) == 2 and parts[1].strip()
        else ("asc" if field == "due_at" else "desc")
    )
    if field not in SORT_COLUMNS or direction not in {"asc", "desc"}:
        raise UnsupportedFilterError(f"Unknown sort value: {raw}.")
    return SORT_COLUMNS[field], direction


def list_follow_ups(
    db: Session,
    organization_id: UUID,
    *,
    scope: FollowUpScope,
    lead_id: UUID | None,
    assigned_to: UUID | None,
    sort: str | None,
    page: int,
    page_size: int,
    timezone_name: str,
    now: datetime | None = None,
) -> FollowUpListRead:
    moment = now or utcnow()
    zone = _zone(timezone_name)
    local_date = moment.astimezone(zone).date()
    start_today = datetime.combine(local_date, time.min, tzinfo=zone).astimezone(UTC)
    start_tomorrow = start_today + timedelta(days=1)

    base: list[Any] = [
        FollowUp.organization_id == organization_id,
        Lead.organization_id == organization_id,
        Lead.deleted_at.is_(None),
    ]
    if lead_id is not None:
        base.append(FollowUp.lead_id == lead_id)
    if assigned_to is not None:
        base.append(FollowUp.assigned_to == assigned_to)

    scope_condition: Any
    if scope is FollowUpScope.TODAY:
        scope_condition = and_(
            FollowUp.status == FollowUpStatus.PENDING.value,
            FollowUp.due_at >= start_today,
            FollowUp.due_at < start_tomorrow,
        )
    elif scope is FollowUpScope.OVERDUE:
        scope_condition = and_(
            FollowUp.status == FollowUpStatus.PENDING.value,
            FollowUp.due_at < start_today,
        )
    elif scope is FollowUpScope.UPCOMING:
        scope_condition = and_(
            FollowUp.status == FollowUpStatus.PENDING.value,
            FollowUp.due_at >= start_tomorrow,
        )
    elif scope is FollowUpScope.COMPLETED:
        scope_condition = FollowUp.status == FollowUpStatus.COMPLETED.value
    else:
        scope_condition = True

    conditions = [*base, scope_condition]

    total = int(
        db.scalar(
            select(func.count())
            .select_from(FollowUp)
            .join(Lead, FollowUp.lead_id == Lead.id)
            .where(*conditions)
        )
        or 0
    )

    counts_row = db.execute(
        select(
            func.sum(
                case(
                    (
                        and_(
                            FollowUp.status == FollowUpStatus.PENDING.value,
                            FollowUp.due_at >= start_today,
                            FollowUp.due_at < start_tomorrow,
                        ),
                        1,
                    ),
                    else_=0,
                )
            ).label("today"),
            func.sum(
                case(
                    (
                        and_(
                            FollowUp.status == FollowUpStatus.PENDING.value,
                            FollowUp.due_at < start_today,
                        ),
                        1,
                    ),
                    else_=0,
                )
            ).label("overdue"),
            func.sum(
                case(
                    (
                        and_(
                            FollowUp.status == FollowUpStatus.PENDING.value,
                            FollowUp.due_at >= start_tomorrow,
                        ),
                        1,
                    ),
                    else_=0,
                )
            ).label("upcoming"),
            func.sum(
                case(
                    (FollowUp.status == FollowUpStatus.COMPLETED.value, 1),
                    else_=0,
                )
            ).label("completed"),
        )
        .select_from(FollowUp)
        .join(Lead, FollowUp.lead_id == Lead.id)
        .where(*base)
    ).one()
    counts = FollowUpCounts(
        today=int(counts_row.today or 0),
        overdue=int(counts_row.overdue or 0),
        upcoming=int(counts_row.upcoming or 0),
        completed=int(counts_row.completed or 0),
    )

    column, direction = _sort_expression(sort)
    order = column.asc() if direction == "asc" else column.desc()

    follow_ups = db.scalars(
        select(FollowUp)
        .join(Lead, FollowUp.lead_id == Lead.id)
        .where(*conditions)
        .order_by(order, FollowUp.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .options(
            selectinload(FollowUp.lead),
            selectinload(FollowUp.assignee),
        )
    ).all()

    total_pages = ceil(total / page_size) if total else 0
    return FollowUpListRead(
        items=[to_follow_up_read(item, now=moment) for item in follow_ups],
        counts=counts,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


__all__ = [
    "cancel_follow_up",
    "complete_follow_up",
    "create_follow_up",
    "get_follow_up",
    "list_follow_ups",
    "reopen_follow_up",
    "to_follow_up_read",
    "update_follow_up",
]
