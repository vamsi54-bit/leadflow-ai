"""Lead, note and activity business rules.

Every query takes ``organization_id`` from the verified access token. Services
never accept a tenant id from a request body, and a resource in another
workspace is reported as ``404`` so its existence is not leaked.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from math import ceil
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import (
    BadRequestError,
    ConflictError,
    FieldValidationError,
    ForbiddenError,
    InvalidTransitionError,
    NotFoundError,
    UnsupportedFilterError,
)
from app.database.types import utcnow
from app.models.activity import Activity
from app.models.ai import AISuggestion
from app.models.enums import (
    ActivityType,
    ActorType,
    ContactMethod,
    LeadPriority,
    LeadSource,
    LeadStatus,
    UserRole,
)
from app.models.follow_up import FollowUp
from app.models.lead import Lead
from app.models.note import LeadNote
from app.models.user import User
from app.schemas.activity import ActivityActor, ActivityRead
from app.schemas.common import Page
from app.schemas.lead import (
    BulkLeadAction,
    BulkLeadUpdate,
    BulkResult,
    BulkSkipped,
    LeadCounts,
    LeadCreate,
    LeadDetailRead,
    LeadRead,
    LeadUpdate,
)
from app.schemas.note import NoteRead
from app.services.automations import (
    enqueue_lead_created_runs,
    enqueue_status_changed_runs,
)

# The canonical transition table from DATABASE_SCHEMA.md §4.
STATUS_TRANSITIONS: dict[LeadStatus, set[LeadStatus]] = {
    LeadStatus.NEW: {LeadStatus.CONTACTED, LeadStatus.LOST, LeadStatus.ARCHIVED},
    LeadStatus.CONTACTED: {
        LeadStatus.QUALIFIED,
        LeadStatus.LOST,
        LeadStatus.ARCHIVED,
    },
    LeadStatus.QUALIFIED: {
        LeadStatus.CONVERTED,
        LeadStatus.LOST,
        LeadStatus.ARCHIVED,
    },
    LeadStatus.CONVERTED: {LeadStatus.CONTACTED, LeadStatus.ARCHIVED},
    LeadStatus.LOST: {LeadStatus.CONTACTED, LeadStatus.ARCHIVED},
    LeadStatus.ARCHIVED: {LeadStatus.NEW},
}

CONTACTED_OR_BEYOND = {
    LeadStatus.CONTACTED,
    LeadStatus.QUALIFIED,
    LeadStatus.CONVERTED,
}

SORT_COLUMNS = {
    "created_at": Lead.created_at,
    "updated_at": Lead.updated_at,
    "name": func.lower(Lead.name),
    "last_activity_at": Lead.last_activity_at,
}

PRIORITY_ORDER = case(
    (Lead.priority == LeadPriority.LOW.value, 1),
    (Lead.priority == LeadPriority.MEDIUM.value, 2),
    (Lead.priority == LeadPriority.HIGH.value, 3),
    (Lead.priority == LeadPriority.URGENT.value, 4),
    else_=5,
)

ACTOR_LABELS = {
    ActorType.USER: "User",
    ActorType.SYSTEM: "System",
    ActorType.AUTOMATION: "Automation",
    ActorType.AI: "AI",
}


def _label(value: str) -> str:
    return value.replace("_", " ").title()


def _validate_owner(db: Session, organization_id: UUID, owner_id: UUID) -> User:
    owner = db.scalar(
        select(User).where(
            User.id == owner_id,
            User.organization_id == organization_id,
            User.is_active.is_(True),
        )
    )
    if owner is None:
        raise FieldValidationError(
            details=[
                {
                    "field": "owner_id",
                    "issue": "Owner must be an active member of this organization.",
                    "type": "value_error",
                }
            ]
        )
    return owner


def _record_activity(
    db: Session,
    *,
    organization_id: UUID,
    lead_id: UUID | None,
    actor: User,
    activity_type: ActivityType,
    summary: str,
    metadata: dict[str, Any] | None = None,
) -> Activity:
    activity = Activity(
        organization_id=organization_id,
        lead_id=lead_id,
        actor_type=ActorType.USER.value,
        actor_user_id=actor.id,
        actor_label=actor.name,
        type=activity_type.value,
        summary=summary,
        metadata_=metadata,
    )
    db.add(activity)
    return activity


def _duplicate_lead_id(
    db: Session,
    organization_id: UUID,
    *,
    email: str | None,
    phone: str | None,
) -> UUID | None:
    conditions = []
    if email:
        conditions.append(func.lower(Lead.email) == email.lower())
    if phone:
        conditions.append(Lead.phone == phone)
    if not conditions:
        return None
    return db.scalar(
        select(Lead.id)
        .where(
            Lead.organization_id == organization_id,
            Lead.deleted_at.is_(None),
            Lead.status != LeadStatus.ARCHIVED.value,
            or_(*conditions),
        )
        .limit(1)
    )


def _pending_follow_up_map(
    db: Session, lead_ids: list[UUID]
) -> dict[UUID, datetime]:
    if not lead_ids:
        return {}
    rows = db.execute(
        select(FollowUp.lead_id, FollowUp.due_at)
        .where(
            FollowUp.lead_id.in_(lead_ids),
            FollowUp.status == "pending",
        )
        .order_by(FollowUp.lead_id, FollowUp.due_at)
    ).all()
    result: dict[UUID, datetime] = {}
    for lead_id, due_at in rows:
        result.setdefault(lead_id, due_at)
    return result


def _next_follow_up_at(db: Session, lead_id: UUID) -> datetime | None:
    return db.scalar(
        select(FollowUp.due_at)
        .where(FollowUp.lead_id == lead_id, FollowUp.status == "pending")
        .order_by(FollowUp.due_at)
        .limit(1)
    )


def to_lead_read(lead: Lead, next_follow_up_at: datetime | None) -> LeadRead:
    owner_name = lead.owner.name if lead.owner is not None else None
    return LeadRead(
        id=lead.id,
        name=lead.name,
        email=lead.email,
        phone=lead.phone,
        course_interest=lead.course_interest,
        preferred_contact_method=(
            ContactMethod(lead.preferred_contact_method)
            if lead.preferred_contact_method
            else None
        ),
        message=lead.message,
        source=LeadSource(lead.source),
        status=LeadStatus(lead.status),
        priority=LeadPriority(lead.priority),
        owner_id=lead.owner_id,
        owner_name=owner_name,
        enquiry_count=lead.enquiry_count,
        next_follow_up_at=next_follow_up_at,
        last_contacted_at=lead.last_contacted_at,
        last_activity_at=lead.last_activity_at,
        converted_at=lead.converted_at,
        created_at=lead.created_at,
        updated_at=lead.updated_at,
    )


def read_lead(db: Session, lead: Lead) -> LeadRead:
    return to_lead_read(lead, _next_follow_up_at(db, lead.id))


def to_activity_read(activity: Activity) -> ActivityRead:
    actor_type = ActorType(activity.actor_type)
    label = activity.actor_label or ACTOR_LABELS[actor_type]
    if activity.actor_user is not None:
        label = activity.actor_user.name
    return ActivityRead(
        id=activity.id,
        lead_id=activity.lead_id,
        actor=ActivityActor(
            type=actor_type,
            user_id=(
                activity.actor_user_id if actor_type is ActorType.USER else None
            ),
            label=label,
        ),
        type=ActivityType(activity.type),
        summary=activity.summary,
        metadata=activity.metadata_,
        created_at=activity.created_at,
    )


def to_note_read(note: LeadNote) -> NoteRead:
    return NoteRead(
        id=note.id,
        lead_id=note.lead_id,
        author_id=note.author_id,
        author_name=note.author.name if note.author is not None else None,
        body=note.body,
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


def get_lead(db: Session, organization_id: UUID, lead_id: UUID) -> Lead:
    lead = db.scalar(
        select(Lead)
        .where(
            Lead.id == lead_id,
            Lead.organization_id == organization_id,
            Lead.deleted_at.is_(None),
        )
        .options(selectinload(Lead.owner))
    )
    if lead is None:
        raise NotFoundError("Lead not found.")
    return lead


def create_lead(
    db: Session,
    *,
    organization_id: UUID,
    actor: User,
    payload: LeadCreate,
    allow_duplicate: bool = False,
) -> Lead:
    email = str(payload.email) if payload.email else None
    phone = payload.phone

    if not allow_duplicate:
        duplicate_id = _duplicate_lead_id(
            db, organization_id, email=email, phone=phone
        )
        if duplicate_id is not None:
            raise ConflictError(
                "A lead with this email or phone already exists.",
                details=[
                    {
                        "field": "email" if email else "phone",
                        "issue": "An active lead already uses this contact detail.",
                        "type": "conflict",
                        "existing_lead_id": str(duplicate_id),
                    }
                ],
            )

    if payload.owner_id is not None:
        _validate_owner(db, organization_id, payload.owner_id)
        owner_id = payload.owner_id
    else:
        owner_id = actor.id

    source = (
        payload.source.value
        if "source" in payload.model_fields_set
        else LeadSource.PHONE.value
    )
    now = utcnow()
    lead = Lead(
        organization_id=organization_id,
        name=payload.name,
        email=email,
        phone=phone,
        course_interest=payload.course_interest,
        preferred_contact_method=(
            payload.preferred_contact_method.value
            if payload.preferred_contact_method
            else None
        ),
        message=payload.message,
        source=source,
        status=LeadStatus.NEW.value,
        priority=payload.priority.value,
        owner_id=owner_id,
        enquiry_count=1,
        last_activity_at=now,
    )
    db.add(lead)
    db.flush()

    _record_activity(
        db,
        organization_id=organization_id,
        lead_id=lead.id,
        actor=actor,
        activity_type=ActivityType.LEAD_CREATED,
        summary=f"Lead created from {_label(source)}.",
        metadata={"source": source},
    )
    enqueue_lead_created_runs(db, organization_id, lead.id)

    db.commit()
    db.refresh(lead)
    return lead


def lead_detail(db: Session, lead: Lead) -> LeadDetailRead:
    base = to_lead_read(lead, _next_follow_up_at(db, lead.id))
    counts = LeadCounts(
        notes=int(
            db.scalar(
                select(func.count())
                .select_from(LeadNote)
                .where(LeadNote.lead_id == lead.id)
            )
            or 0
        ),
        follow_ups_pending=int(
            db.scalar(
                select(func.count())
                .select_from(FollowUp)
                .where(FollowUp.lead_id == lead.id, FollowUp.status == "pending")
            )
            or 0
        ),
        follow_ups_completed=int(
            db.scalar(
                select(func.count())
                .select_from(FollowUp)
                .where(FollowUp.lead_id == lead.id, FollowUp.status == "completed")
            )
            or 0
        ),
        ai_suggestions=int(
            db.scalar(
                select(func.count())
                .select_from(AISuggestion)
                .where(AISuggestion.lead_id == lead.id)
            )
            or 0
        ),
    )
    recent = db.scalars(
        select(Activity)
        .where(Activity.lead_id == lead.id)
        .order_by(Activity.created_at.desc(), Activity.id.asc())
        .limit(5)
        .options(selectinload(Activity.actor_user))
    ).all()
    return LeadDetailRead(
        **base.model_dump(),
        counts=counts,
        recent_activity=[to_activity_read(item) for item in recent],
    )


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def _like_pattern(value: str) -> str:
    escaped = (
        value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_").lower()
    )
    return f"%{escaped}%"


def _sort_expression(sort: str | None) -> tuple[str, str]:
    raw = sort or "created_at:desc"
    parts = raw.split(":")
    field = parts[0].strip()
    if len(parts) > 2 or not field:
        raise UnsupportedFilterError("Unknown sort value.")
    direction = (
        parts[1].strip().lower()
        if len(parts) == 2 and parts[1].strip()
        else ("asc" if field == "name" else "desc")
    )
    if field not in {*SORT_COLUMNS, "priority"} or direction not in {"asc", "desc"}:
        raise UnsupportedFilterError(f"Unknown sort value: {raw}.")
    return field, direction


def list_leads(
    db: Session,
    organization_id: UUID,
    *,
    q: str | None,
    statuses: list[str] | None,
    priorities: list[str] | None,
    sources: list[str] | None,
    owner_id: UUID | None,
    has_follow_up: bool | None,
    created_from: date | None,
    created_to: date | None,
    sort: str | None,
    page: int,
    page_size: int,
    timezone_name: str,
) -> Page[LeadRead]:
    if created_from and created_to and created_from > created_to:
        raise BadRequestError("created_from must be on or before created_to.")

    conditions: list[Any] = [
        Lead.organization_id == organization_id,
        Lead.deleted_at.is_(None),
    ]
    if q:
        pattern = _like_pattern(q)
        conditions.append(
            or_(
                func.lower(Lead.name).like(pattern, escape="\\"),
                func.lower(Lead.email).like(pattern, escape="\\"),
                func.lower(Lead.phone).like(pattern, escape="\\"),
                func.lower(Lead.course_interest).like(pattern, escape="\\"),
            )
        )
    if statuses:
        conditions.append(Lead.status.in_(statuses))
    if priorities:
        conditions.append(Lead.priority.in_(priorities))
    if sources:
        conditions.append(Lead.source.in_(sources))
    if owner_id is not None:
        conditions.append(Lead.owner_id == owner_id)
    if has_follow_up is not None:
        pending = Lead.follow_ups.any(FollowUp.status == "pending")
        conditions.append(pending if has_follow_up else ~pending)

    zone = _zone(timezone_name)
    if created_from is not None:
        start = datetime.combine(created_from, time.min, tzinfo=zone).astimezone(UTC)
        conditions.append(Lead.created_at >= start)
    if created_to is not None:
        end = datetime.combine(
            created_to + timedelta(days=1), time.min, tzinfo=zone
        ).astimezone(UTC)
        conditions.append(Lead.created_at < end)

    total = int(
        db.scalar(select(func.count()).select_from(Lead).where(*conditions)) or 0
    )

    field, direction = _sort_expression(sort)
    expression = PRIORITY_ORDER if field == "priority" else SORT_COLUMNS[field]
    order = expression.asc() if direction == "asc" else expression.desc()

    leads = db.scalars(
        select(Lead)
        .where(*conditions)
        .order_by(order, Lead.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .options(selectinload(Lead.owner))
    ).all()

    next_map = _pending_follow_up_map(db, [lead.id for lead in leads])
    items = [to_lead_read(lead, next_map.get(lead.id)) for lead in leads]
    total_pages = ceil(total / page_size) if total else 0
    return Page[LeadRead](
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


def _apply_status(lead: Lead, target: LeadStatus, now: datetime) -> None:
    current = LeadStatus(lead.status)
    lead.status = target.value
    if target is LeadStatus.CONVERTED and current is not LeadStatus.CONVERTED:
        lead.converted_at = now
    elif current is LeadStatus.CONVERTED and target is not LeadStatus.CONVERTED:
        lead.converted_at = None
    if target in CONTACTED_OR_BEYOND and lead.last_contacted_at is None:
        lead.last_contacted_at = now


def update_lead(
    db: Session, lead: Lead, payload: LeadUpdate, actor: User
) -> Lead:
    fields = payload.model_fields_set
    if "name" in fields and payload.name is None:
        raise FieldValidationError(
            details=[
                {
                    "field": "name",
                    "issue": "Name cannot be empty.",
                    "type": "value_error",
                }
            ]
        )
    if "status" in fields and payload.status is None:
        raise FieldValidationError(
            details=[
                {
                    "field": "status",
                    "issue": "Status cannot be null.",
                    "type": "value_error",
                }
            ]
        )
    if "priority" in fields and payload.priority is None:
        raise FieldValidationError(
            details=[
                {
                    "field": "priority",
                    "issue": "Priority cannot be null.",
                    "type": "value_error",
                }
            ]
        )

    new_email = (
        str(payload.email)
        if "email" in fields and payload.email is not None
        else (None if "email" in fields else lead.email)
    )
    new_phone = (
        payload.phone
        if "phone" in fields and payload.phone is not None
        else (None if "phone" in fields else lead.phone)
    )
    if not new_email and not new_phone:
        raise FieldValidationError(
            details=[
                {
                    "field": "email",
                    "issue": "A lead must keep an email address or a phone number.",
                    "type": "value_error",
                }
            ]
        )

    if ("email" in fields or "phone" in fields) and (
        new_email != lead.email or new_phone != lead.phone
    ):
        duplicate_id = _duplicate_lead_id(
            db, lead.organization_id, email=new_email, phone=new_phone
        )
        if duplicate_id is not None and duplicate_id != lead.id:
            raise ConflictError(
                "A lead with this email or phone already exists.",
                details=[
                    {
                        "field": "email" if new_email else "phone",
                        "issue": "An active lead already uses this contact detail.",
                        "type": "conflict",
                        "existing_lead_id": str(duplicate_id),
                    }
                ],
            )

    if "owner_id" in fields and payload.owner_id is not None:
        _validate_owner(db, lead.organization_id, payload.owner_id)

    now = utcnow()
    changed = False
    activities: list[tuple[ActivityType, str, dict[str, Any]]] = []
    status_transition: tuple[LeadStatus, LeadStatus, str] | None = None

    if "status" in fields and payload.status is not None:
        current = LeadStatus(lead.status)
        target = payload.status
        if target is not current:
            if target not in STATUS_TRANSITIONS[current]:
                raise InvalidTransitionError(
                    f"Cannot change status from {current.value} to {target.value}.",
                    details=[
                        {
                            "field": "status",
                            "issue": f"{current.value} cannot become {target.value}.",
                            "type": "invalid_transition",
                        }
                    ],
                )
            _apply_status(lead, target, now)
            changed = True
            transition_id = str(uuid4())
            status_transition = (current, target, transition_id)
            activities.append(
                (
                    ActivityType.STATUS_CHANGED,
                    f"Status changed from {_label(current.value)} to {_label(target.value)}.",
                    {
                        "from": current.value,
                        "to": target.value,
                        "transition_id": transition_id,
                    },
                )
            )

    if "priority" in fields and payload.priority is not None:
        target_priority = payload.priority
        current_priority = LeadPriority(lead.priority)
        if target_priority is not current_priority:
            lead.priority = target_priority.value
            changed = True
            activities.append(
                (
                    ActivityType.PRIORITY_CHANGED,
                    (
                        "Priority changed from "
                        f"{_label(current_priority.value)} to "
                        f"{_label(target_priority.value)}."
                    ),
                    {"from": current_priority.value, "to": target_priority.value},
                )
            )

    if "owner_id" in fields and payload.owner_id != lead.owner_id:
        old_owner_id = lead.owner_id
        old_owner_name = (
            db.get(User, old_owner_id).name if old_owner_id is not None else None
        )
        new_owner_name = (
            db.get(User, payload.owner_id).name
            if payload.owner_id is not None
            else None
        )
        lead.owner_id = payload.owner_id
        changed = True
        activities.append(
            (
                ActivityType.OWNER_CHANGED,
                (
                    f"Owner changed from {old_owner_name or 'Unassigned'} to "
                    f"{new_owner_name or 'Unassigned'}."
                ),
                {
                    "from": str(old_owner_id) if old_owner_id else None,
                    "to": str(payload.owner_id) if payload.owner_id else None,
                },
            )
        )

    other_fields = {
        "name",
        "email",
        "phone",
        "course_interest",
        "preferred_contact_method",
        "message",
    }
    changed_other: list[str] = []
    for field in other_fields:
        if field not in fields:
            continue
        if field == "name":
            value: Any = payload.name
        elif field == "email":
            value = new_email
        elif field == "phone":
            value = new_phone
        elif field == "preferred_contact_method":
            value = (
                payload.preferred_contact_method.value
                if payload.preferred_contact_method
                else None
            )
        else:
            value = getattr(payload, field)
        current_value = getattr(lead, field)
        if value == current_value:
            continue
        setattr(lead, field, value)
        changed_other.append(field)
        changed = True

    if changed_other:
        activities.append(
            (
                ActivityType.LEAD_UPDATED,
                "Lead details updated.",
                {"fields": sorted(changed_other)},
            )
        )

    if changed:
        lead.last_activity_at = now
        for activity_type, summary, metadata in activities:
            _record_activity(
                db,
                organization_id=lead.organization_id,
                lead_id=lead.id,
                actor=actor,
                activity_type=activity_type,
                summary=summary,
                metadata=metadata,
            )
        if status_transition is not None:
            from_status, to_status, transition_id = status_transition
            enqueue_status_changed_runs(
                db,
                lead.organization_id,
                lead.id,
                from_status=from_status.value,
                to_status=to_status.value,
                transition_id=transition_id,
            )
        db.commit()
        db.refresh(lead)
    return lead


def delete_lead(db: Session, lead: Lead) -> None:
    lead.deleted_at = utcnow()
    db.commit()


def bulk_update(
    db: Session, organization_id: UUID, payload: BulkLeadUpdate, actor: User
) -> BulkResult:
    target_owner: User | None = None
    target_owner_id: UUID | None = None
    if payload.action is BulkLeadAction.ASSIGN:
        target_owner_id = UUID(str(payload.value))
        target_owner = _validate_owner(db, organization_id, target_owner_id)

    now = utcnow()
    updated = 0
    skipped: list[BulkSkipped] = []

    for lead_id in payload.ids:
        lead = db.scalar(
            select(Lead).where(
                Lead.id == lead_id,
                Lead.organization_id == organization_id,
                Lead.deleted_at.is_(None),
            )
        )
        if lead is None:
            skipped.append(BulkSkipped(id=lead_id, reason="not_found"))
            continue

        current = LeadStatus(lead.status)
        activity_type: ActivityType | None = None
        summary = ""
        metadata: dict[str, Any] = {}

        if payload.action is BulkLeadAction.ARCHIVE:
            if current is LeadStatus.ARCHIVED:
                skipped.append(BulkSkipped(id=lead_id, reason="invalid_transition"))
                continue
            _apply_status(lead, LeadStatus.ARCHIVED, now)
            activity_type = ActivityType.LEAD_ARCHIVED
            summary = f"Lead archived from {_label(current.value)}."
            metadata = {"from": current.value, "to": LeadStatus.ARCHIVED.value}
        elif payload.action is BulkLeadAction.RESTORE:
            if current is not LeadStatus.ARCHIVED:
                skipped.append(BulkSkipped(id=lead_id, reason="invalid_transition"))
                continue
            _apply_status(lead, LeadStatus.NEW, now)
            activity_type = ActivityType.LEAD_RESTORED
            summary = "Lead restored to New."
            metadata = {"from": current.value, "to": LeadStatus.NEW.value}
        elif payload.action is BulkLeadAction.SET_STATUS:
            target = LeadStatus(str(payload.value))
            if target is current:
                skipped.append(BulkSkipped(id=lead_id, reason="no_change"))
                continue
            if target not in STATUS_TRANSITIONS[current]:
                skipped.append(BulkSkipped(id=lead_id, reason="invalid_transition"))
                continue
            _apply_status(lead, target, now)
            activity_type = ActivityType.STATUS_CHANGED
            summary = (
                f"Status changed from {_label(current.value)} to {_label(target.value)}."
            )
            metadata = {"from": current.value, "to": target.value}
        elif payload.action is BulkLeadAction.SET_PRIORITY:
            target_priority = LeadPriority(str(payload.value))
            current_priority = LeadPriority(lead.priority)
            if target_priority is current_priority:
                skipped.append(BulkSkipped(id=lead_id, reason="no_change"))
                continue
            lead.priority = target_priority.value
            activity_type = ActivityType.PRIORITY_CHANGED
            summary = (
                f"Priority changed from {_label(current_priority.value)} to "
                f"{_label(target_priority.value)}."
            )
            metadata = {"from": current_priority.value, "to": target_priority.value}
        elif payload.action is BulkLeadAction.ASSIGN:
            if lead.owner_id == target_owner_id:
                skipped.append(BulkSkipped(id=lead_id, reason="no_change"))
                continue
            lead.owner_id = target_owner_id
            activity_type = ActivityType.OWNER_CHANGED
            summary = f"Owner changed to {target_owner.name if target_owner else 'Unassigned'}."
            metadata = {
                "from": None,
                "to": str(target_owner_id) if target_owner_id else None,
            }
        else:  # pragma: no cover - the schema restricts the action
            skipped.append(BulkSkipped(id=lead_id, reason="unsupported_action"))
            continue

        lead.last_activity_at = now
        _record_activity(
            db,
            organization_id=organization_id,
            lead_id=lead.id,
            actor=actor,
            activity_type=activity_type,
            summary=summary,
            metadata=metadata,
        )
        new_status = LeadStatus(lead.status)
        if new_status is not current:
            enqueue_status_changed_runs(
                db,
                organization_id,
                lead.id,
                from_status=current.value,
                to_status=new_status.value,
                transition_id=str(uuid4()),
            )
        updated += 1

    db.commit()
    return BulkResult(updated=updated, skipped=skipped)


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------


def list_notes(
    db: Session, lead: Lead, *, page: int, page_size: int
) -> Page[NoteRead]:
    total = int(
        db.scalar(
            select(func.count())
            .select_from(LeadNote)
            .where(LeadNote.lead_id == lead.id)
        )
        or 0
    )
    notes = db.scalars(
        select(LeadNote)
        .where(LeadNote.lead_id == lead.id)
        .order_by(LeadNote.created_at.desc(), LeadNote.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .options(selectinload(LeadNote.author))
    ).all()
    total_pages = ceil(total / page_size) if total else 0
    return Page[NoteRead](
        items=[to_note_read(note) for note in notes],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


def create_note(db: Session, lead: Lead, actor: User, body: str) -> LeadNote:
    now = utcnow()
    note = LeadNote(
        organization_id=lead.organization_id,
        lead_id=lead.id,
        author_id=actor.id,
        body=body.strip(),
    )
    db.add(note)
    db.flush()
    _record_activity(
        db,
        organization_id=lead.organization_id,
        lead_id=lead.id,
        actor=actor,
        activity_type=ActivityType.NOTE_ADDED,
        summary="Note added.",
        metadata={"note_id": str(note.id)},
    )
    lead.last_activity_at = now
    db.commit()
    db.refresh(note)
    return note


def get_note(
    db: Session, organization_id: UUID, note_id: UUID, lead_id: UUID | None = None
) -> LeadNote:
    conditions = [
        LeadNote.id == note_id,
        LeadNote.organization_id == organization_id,
    ]
    if lead_id is not None:
        conditions.append(LeadNote.lead_id == lead_id)
    note = db.scalar(select(LeadNote).where(*conditions))
    if note is None:
        raise NotFoundError("Note not found.")
    return note


def _ensure_note_permission(note: LeadNote, actor: User) -> None:
    if (
        note.author_id is not None
        and note.author_id != actor.id
        and actor.role != UserRole.OWNER.value
    ):
        raise ForbiddenError("Only the author or workspace owner can change this note.")


def update_note(db: Session, note: LeadNote, actor: User, body: str) -> LeadNote:
    _ensure_note_permission(note, actor)
    lead = db.get(Lead, note.lead_id)
    note.body = body.strip()
    _record_activity(
        db,
        organization_id=note.organization_id,
        lead_id=note.lead_id,
        actor=actor,
        activity_type=ActivityType.NOTE_UPDATED,
        summary="Note updated.",
        metadata={"note_id": str(note.id)},
    )
    if lead is not None:
        lead.last_activity_at = utcnow()
    db.commit()
    db.refresh(note)
    return note


def delete_note(db: Session, note: LeadNote, actor: User) -> None:
    _ensure_note_permission(note, actor)
    lead = db.get(Lead, note.lead_id)
    note_id = note.id
    lead_id = note.lead_id
    organization_id = note.organization_id
    db.delete(note)
    db.flush()
    _record_activity(
        db,
        organization_id=organization_id,
        lead_id=lead_id,
        actor=actor,
        activity_type=ActivityType.NOTE_DELETED,
        summary="Note deleted.",
        metadata={"note_id": str(note_id)},
    )
    if lead is not None:
        lead.last_activity_at = utcnow()
    db.commit()


# ---------------------------------------------------------------------------
# Activity
# ---------------------------------------------------------------------------


def list_activity(
    db: Session,
    lead: Lead,
    *,
    types: list[str] | None,
    page: int,
    page_size: int,
) -> Page[ActivityRead]:
    conditions = [
        Activity.lead_id == lead.id,
        Activity.organization_id == lead.organization_id,
    ]
    if types:
        conditions.append(Activity.type.in_(types))
    total = int(
        db.scalar(select(func.count()).select_from(Activity).where(*conditions)) or 0
    )
    activities = db.scalars(
        select(Activity)
        .where(*conditions)
        .order_by(Activity.created_at.desc(), Activity.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .options(selectinload(Activity.actor_user))
    ).all()
    total_pages = ceil(total / page_size) if total else 0
    return Page[ActivityRead](
        items=[to_activity_read(item) for item in activities],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


__all__ = [
    "STATUS_TRANSITIONS",
    "bulk_update",
    "create_lead",
    "create_note",
    "delete_lead",
    "delete_note",
    "get_lead",
    "get_note",
    "lead_detail",
    "list_activity",
    "list_leads",
    "list_notes",
    "to_activity_read",
    "to_lead_read",
    "to_note_read",
    "update_lead",
    "update_note",
]
