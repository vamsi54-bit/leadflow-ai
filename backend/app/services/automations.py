"""Automation configuration, provisioning and run queuing.

Phase 5 defines the five workflows and queues ``lead_created`` runs. Phase 6
adds validated configuration updates, event/recurring run enqueueing, and the
query surfaces used by the Automation Center. Execution itself lives in
``app.automation.engine`` so the business rules stay testable without HTTP.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, time, timedelta
from math import ceil
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import FieldValidationError, NotFoundError, UnsupportedFilterError
from app.core.security import hash_token
from app.database.types import utcnow
from app.models.automation import Automation, AutomationRun
from app.models.enums import (
    AUTOMATION_CONTRACT,
    AutomationKey,
    AutomationTrigger,
    LeadStatus,
    NotificationStatus,
    RunStatus,
)
from app.models.follow_up import FollowUp
from app.models.lead import Lead
from app.models.notification import Notification
from app.models.organization import Organization
from app.schemas.automation import (
    AutomationLastRun,
    AutomationRead,
    AutomationRunCounts,
    AutomationRunRead,
    AutomationUpdate,
    NotificationRead,
)
from app.schemas.common import Page

DEFAULT_AUTOMATIONS: dict[AutomationKey, dict[str, Any]] = {
    AutomationKey.NEW_LEAD_ACKNOWLEDGEMENT: {
        "name": "Acknowledge new enquiries",
        "description": "Emails the enquirer a confirmation within a minute of arrival.",
        "config": {
            "subject_template": "We received your enquiry",
            "body_template": (
                "Hi {{lead_name}}, thank you for contacting {{organization_name}}. "
                "We will get back to you shortly."
            ),
        },
    },
    AutomationKey.OWNER_NEW_LEAD_ALERT: {
        "name": "Alert the owner about new leads",
        "description": "Notifies the workspace owner when a new enquiry arrives.",
        "config": {
            "subject_template": "New enquiry: {{lead_name}}",
            "body_template": (
                "A new enquiry from {{lead_name}} ({{course_interest}}) has arrived."
            ),
        },
    },
    AutomationKey.FOLLOW_UP_REMINDER: {
        "name": "Remind about due follow-ups",
        "description": "Sends a reminder before a scheduled follow-up becomes due.",
        "config": {
            "subject_template": "Follow-up due: {{lead_name}}",
            "body_template": (
                "Your follow-up with {{lead_name}} is due {{follow_up_due}}."
            ),
            "max_reminders": 2,
        },
    },
    AutomationKey.INACTIVE_LEAD_DETECTION: {
        "name": "Re-engage inactive leads",
        "description": "Creates a follow-up when a lead has had no activity for several days.",
        "config": {
            "inactive_after_days": 7,
            "due_in_days": 1,
            "notes_template": "Re-engage {{lead_name}}",
        },
    },
    AutomationKey.STATUS_CHANGE_NOTIFICATION: {
        "name": "Notify when a lead is converted",
        "description": "Emails the owner when a lead reaches a chosen status.",
        "config": {
            "subject_template": "Lead converted: {{lead_name}}",
            "body_template": "{{lead_name}} is now {{status}}.",
            "notify_on": ["converted"],
        },
    },
}

ENABLED_BY_DEFAULT = {
    AutomationKey.NEW_LEAD_ACKNOWLEDGEMENT,
    AutomationKey.OWNER_NEW_LEAD_ALERT,
}

# Templates may interpolate stored fields only. Unknown variables are rejected
# when configuration is saved, never silently rendered as an empty string.
TEMPLATE_VARIABLES = {
    "lead_name",
    "course_interest",
    "organization_name",
    "owner_name",
    "follow_up_due",
    "status",
    "from_status",
    "to_status",
}

TEMPLATE_RE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")

SEND_EMAIL_KEYS = {
    AutomationKey.NEW_LEAD_ACKNOWLEDGEMENT,
    AutomationKey.OWNER_NEW_LEAD_ALERT,
    AutomationKey.FOLLOW_UP_REMINDER,
    AutomationKey.STATUS_CHANGE_NOTIFICATION,
}

RUN_SORT_COLUMNS = {
    "created_at": AutomationRun.created_at,
    "finished_at": AutomationRun.finished_at,
    "status": AutomationRun.status,
}

NOTIFICATION_SORT_COLUMNS = {
    "created_at": Notification.created_at,
    "sent_at": Notification.sent_at,
    "status": Notification.status,
}


def _field_error(field: str, issue: str) -> FieldValidationError:
    return FieldValidationError(
        details=[{"field": field, "issue": issue, "type": "value_error"}]
    )


def _zone(name: str | None) -> Any:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    try:
        return ZoneInfo(name or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def _date_range(
    *, from_: date | None, to: date | None, timezone_name: str
) -> tuple[datetime | None, datetime | None]:
    zone = _zone(timezone_name)
    start = (
        datetime.combine(from_, time.min, tzinfo=zone).astimezone(UTC)
        if from_ is not None
        else None
    )
    end = (
        datetime.combine(to + timedelta(days=1), time.min, tzinfo=zone).astimezone(UTC)
        if to is not None
        else None
    )
    return start, end


def _validate_sort(
    raw: str | None, columns: dict[str, Any], *, default: str
) -> tuple[Any, str]:
    value = raw or default
    parts = value.split(":")
    field = parts[0].strip()
    if len(parts) > 2 or not field:
        raise UnsupportedFilterError("Unknown sort value.")
    direction = (
        parts[1].strip().lower()
        if len(parts) == 2 and parts[1].strip()
        else ("asc" if field not in {"created_at", "finished_at", "sent_at"} else "desc")
    )
    if field not in columns or direction not in {"asc", "desc"}:
        raise UnsupportedFilterError(f"Unknown sort value: {value}.")
    return columns[field], direction


def provision_default_automations(
    db: Session, organization_id: UUID
) -> list[Automation]:
    """Create the five documented automations for a new workspace."""

    created: list[Automation] = []
    for key, spec in DEFAULT_AUTOMATIONS.items():
        trigger, action = AUTOMATION_CONTRACT[key]
        automation = Automation(
            organization_id=organization_id,
            key=key.value,
            name=str(spec["name"]),
            description=str(spec["description"]),
            trigger=trigger.value,
            action_type=action.value,
            config=dict(spec["config"]),
            is_enabled=key in ENABLED_BY_DEFAULT,
        )
        db.add(automation)
        created.append(automation)
    db.flush()
    return created


def enqueue_lead_created_runs(db: Session, organization_id: UUID, lead_id: UUID) -> int:
    """Record one queued run per enabled ``lead_created`` automation.

    The unique idempotency key is derived from the lead and automation ids, so
    a retried request cannot enqueue a duplicate send.
    """

    automations = db.scalars(
        select(Automation).where(
            Automation.organization_id == organization_id,
            Automation.trigger == AutomationTrigger.LEAD_CREATED.value,
            Automation.is_enabled.is_(True),
        )
    ).all()

    queued = 0
    for automation in automations:
        key = hash_token(f"lead_created:{lead_id}:{automation.id}")
        exists = db.scalar(
            select(AutomationRun.id).where(AutomationRun.idempotency_key == key)
        )
        if exists is not None:
            continue
        db.add(
            AutomationRun(
                organization_id=organization_id,
                automation_id=automation.id,
                lead_id=lead_id,
                trigger=automation.trigger,
                status=RunStatus.QUEUED.value,
                idempotency_key=key,
            )
        )
        queued += 1
    db.flush()
    return queued


def enqueue_status_changed_runs(
    db: Session,
    organization_id: UUID,
    lead_id: UUID,
    *,
    from_status: str,
    to_status: str,
    transition_id: UUID | str,
) -> int:
    """Queue enabled status-change workflows whose ``notify_on`` matches."""

    automations = db.scalars(
        select(Automation).where(
            Automation.organization_id == organization_id,
            Automation.trigger == AutomationTrigger.LEAD_STATUS_CHANGED.value,
            Automation.is_enabled.is_(True),
        )
    ).all()

    queued = 0
    for automation in automations:
        notify_on = (automation.config or {}).get("notify_on") or []
        if to_status not in notify_on:
            continue
        key = hash_token(
            "status_changed:"
            f"{automation.id}:{lead_id}:{from_status}:{to_status}:{transition_id}"
        )
        if db.scalar(
            select(AutomationRun.id).where(AutomationRun.idempotency_key == key)
        ) is not None:
            continue
        db.add(
            AutomationRun(
                organization_id=organization_id,
                automation_id=automation.id,
                lead_id=lead_id,
                trigger=automation.trigger,
                status=RunStatus.QUEUED.value,
                idempotency_key=key,
            )
        )
        queued += 1
    db.flush()
    return queued


def enqueue_follow_up_due_runs(
    db: Session, now: datetime, *, limit: int = 200
) -> int:
    """Queue one reminder per automation, follow-up and due timestamp."""

    automations = db.scalars(
        select(Automation).where(
            Automation.trigger == AutomationTrigger.FOLLOW_UP_DUE.value,
            Automation.is_enabled.is_(True),
        )
    ).all()

    queued = 0
    for automation in automations:
        follow_ups = db.scalars(
            select(FollowUp)
            .join(Lead, FollowUp.lead_id == Lead.id)
            .where(
                FollowUp.organization_id == automation.organization_id,
                FollowUp.status == "pending",
                FollowUp.due_at <= now,
                Lead.deleted_at.is_(None),
            )
            .order_by(FollowUp.due_at)
            .limit(limit)
        ).all()
        for follow_up in follow_ups:
            key = hash_token(
                "follow_up_due:"
                f"{automation.id}:{follow_up.id}:{follow_up.due_at.isoformat()}"
            )
            if db.scalar(
                select(AutomationRun.id).where(AutomationRun.idempotency_key == key)
            ) is not None:
                continue
            db.add(
                AutomationRun(
                    organization_id=automation.organization_id,
                    automation_id=automation.id,
                    lead_id=follow_up.lead_id,
                    follow_up_id=follow_up.id,
                    trigger=automation.trigger,
                    status=RunStatus.QUEUED.value,
                    idempotency_key=key,
                )
            )
            queued += 1
    db.flush()
    return queued


def enqueue_inactive_lead_runs(
    db: Session, now: datetime, *, limit: int = 200
) -> int:
    """Queue inactive-lead workflows once per lead per inactivity bucket."""

    automations = db.scalars(
        select(Automation).where(
            Automation.trigger == AutomationTrigger.LEAD_INACTIVE.value,
            Automation.is_enabled.is_(True),
        )
    ).all()

    queued = 0
    for automation in automations:
        days = int((automation.config or {}).get("inactive_after_days", 7))
        organization = db.get(Organization, automation.organization_id)
        zone = _zone(organization.timezone if organization is not None else "UTC")
        threshold = now - timedelta(days=days)
        leads = db.scalars(
            select(Lead)
            .where(
                Lead.organization_id == automation.organization_id,
                Lead.deleted_at.is_(None),
                Lead.status.in_(
                    [
                        LeadStatus.NEW.value,
                        LeadStatus.CONTACTED.value,
                        LeadStatus.QUALIFIED.value,
                    ]
                ),
                Lead.last_activity_at < threshold,
                ~Lead.follow_ups.any(FollowUp.status == "pending"),
            )
            .order_by(Lead.last_activity_at)
            .limit(limit)
        ).all()
        for lead in leads:
            bucket = (lead.last_activity_at + timedelta(days=days)).astimezone(zone)
            key = hash_token(
                "lead_inactive:"
                f"{automation.id}:{lead.id}:{bucket.date().isoformat()}"
            )
            if db.scalar(
                select(AutomationRun.id).where(AutomationRun.idempotency_key == key)
            ) is not None:
                continue
            db.add(
                AutomationRun(
                    organization_id=automation.organization_id,
                    automation_id=automation.id,
                    lead_id=lead.id,
                    trigger=automation.trigger,
                    status=RunStatus.QUEUED.value,
                    idempotency_key=key,
                )
            )
            queued += 1
    db.flush()
    return queued


def validate_template(value: Any, *, field: str, max_length: int) -> str:
    if not isinstance(value, str):
        raise _field_error(field, "Template must be a string.")
    text = value.strip()
    if not text:
        raise _field_error(field, "Template cannot be empty.")
    if len(text) > max_length:
        raise _field_error(field, f"Template must be at most {max_length} characters.")

    matches = TEMPLATE_RE.findall(text)
    remainder = TEMPLATE_RE.sub("", text)
    if "{{" in remainder or "}}" in remainder:
        raise _field_error(field, "Malformed template expression.")

    unknown = sorted({name for name in matches if name not in TEMPLATE_VARIABLES})
    if unknown:
        raise _field_error(
            field, f"Unknown template variable: {unknown[0]}."
        )
    return text


def validate_config(key: AutomationKey | str, config: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalise one workflow's config document."""

    automation_key = AutomationKey(key)
    if not isinstance(config, dict):
        raise _field_error("config", "Config must be an object.")

    if automation_key in SEND_EMAIL_KEYS:
        allowed = {"subject_template", "body_template"}
        if automation_key is AutomationKey.FOLLOW_UP_REMINDER:
            allowed.add("max_reminders")
        if automation_key is AutomationKey.STATUS_CHANGE_NOTIFICATION:
            allowed.add("notify_on")
        unknown_keys = sorted(set(config) - allowed)
        if unknown_keys:
            raise _field_error(
                f"config.{unknown_keys[0]}",
                f"Unknown configuration field: {unknown_keys[0]}.",
            )

        subject = validate_template(
            config.get("subject_template"),
            field="config.subject_template",
            max_length=200,
        )
        body = validate_template(
            config.get("body_template"),
            field="config.body_template",
            max_length=5000,
        )
        normalised: dict[str, Any] = {
            "subject_template": subject,
            "body_template": body,
        }

        if automation_key is AutomationKey.FOLLOW_UP_REMINDER:
            max_reminders = config.get("max_reminders", 2)
            if (
                isinstance(max_reminders, bool)
                or not isinstance(max_reminders, int)
                or not 1 <= max_reminders <= 10
            ):
                raise _field_error(
                    "config.max_reminders",
                    "max_reminders must be an integer between 1 and 10.",
                )
            normalised["max_reminders"] = max_reminders

        if automation_key is AutomationKey.STATUS_CHANGE_NOTIFICATION:
            notify_on = config.get("notify_on", ["converted"])
            if not isinstance(notify_on, list) or not notify_on:
                raise _field_error(
                    "config.notify_on",
                    "notify_on must be a non-empty list of lead statuses.",
                )
            allowed_statuses = {item.value for item in LeadStatus}
            values: list[str] = []
            for item in notify_on:
                if not isinstance(item, str) or item not in allowed_statuses:
                    raise _field_error(
                        "config.notify_on",
                        f"Unknown lead status in notify_on: {item!r}.",
                    )
                if item not in values:
                    values.append(item)
            normalised["notify_on"] = values

        return normalised

    # inactive_lead_detection -> create_follow_up
    allowed = {"inactive_after_days", "due_in_days", "notes_template"}
    unknown_keys = sorted(set(config) - allowed)
    if unknown_keys:
        raise _field_error(
            f"config.{unknown_keys[0]}",
            f"Unknown configuration field: {unknown_keys[0]}.",
        )
    inactive_after_days = config.get("inactive_after_days", 7)
    if (
        isinstance(inactive_after_days, bool)
        or not isinstance(inactive_after_days, int)
        or not 1 <= inactive_after_days <= 365
    ):
        raise _field_error(
            "config.inactive_after_days",
            "inactive_after_days must be an integer between 1 and 365.",
        )
    due_in_days = config.get("due_in_days", 1)
    if (
        isinstance(due_in_days, bool)
        or not isinstance(due_in_days, int)
        or not 0 <= due_in_days <= 30
    ):
        raise _field_error(
            "config.due_in_days",
            "due_in_days must be an integer between 0 and 30.",
        )
    notes_template = validate_template(
        config.get("notes_template"),
        field="config.notes_template",
        max_length=1000,
    )
    return {
        "inactive_after_days": inactive_after_days,
        "due_in_days": due_in_days,
        "notes_template": notes_template,
    }


def update_automation(
    db: Session, automation: Automation, payload: AutomationUpdate
) -> Automation:
    fields = payload.model_fields_set
    if "config" in fields:
        if payload.config is None:
            raise _field_error("config", "Config cannot be null.")
        merged = {**(automation.config or {}), **payload.config}
        automation.config = validate_config(automation.key, merged)
    if "is_enabled" in fields and payload.is_enabled is not None:
        automation.is_enabled = payload.is_enabled
    db.commit()
    db.refresh(automation)
    return automation


def get_automation(
    db: Session, organization_id: UUID, automation_id: UUID
) -> Automation:
    automation = db.scalar(
        select(Automation).where(
            Automation.id == automation_id,
            Automation.organization_id == organization_id,
        )
    )
    if automation is None:
        raise NotFoundError("Automation not found.")
    return automation


def to_automation_read(db: Session, automation: Automation) -> AutomationRead:
    last = db.scalar(
        select(AutomationRun)
        .where(AutomationRun.automation_id == automation.id)
        .order_by(AutomationRun.created_at.desc(), AutomationRun.id.asc())
        .limit(1)
    )
    since = utcnow() - timedelta(hours=24)
    count_rows = db.execute(
        select(AutomationRun.status, func.count())
        .where(
            AutomationRun.organization_id == automation.organization_id,
            AutomationRun.automation_id == automation.id,
            AutomationRun.created_at >= since,
        )
        .group_by(AutomationRun.status)
    ).all()
    counts = {str(status): int(count) for status, count in count_rows}
    return AutomationRead(
        id=automation.id,
        key=AutomationKey(automation.key),
        name=automation.name,
        description=automation.description,
        trigger=AutomationTrigger(automation.trigger),
        action_type=automation.action_type,
        config=automation.config or {},
        is_enabled=automation.is_enabled,
        last_run=(
            AutomationLastRun(status=RunStatus(last.status), at=last.created_at)
            if last is not None
            else None
        ),
        runs_last_24h=AutomationRunCounts(
            succeeded=counts.get(RunStatus.SUCCEEDED.value, 0),
            failed=counts.get(RunStatus.FAILED.value, 0),
            skipped=counts.get(RunStatus.SKIPPED.value, 0),
        ),
        updated_at=automation.updated_at,
    )


def list_automations(db: Session, organization_id: UUID) -> list[AutomationRead]:
    automations = db.scalars(
        select(Automation)
        .where(Automation.organization_id == organization_id)
        .order_by(Automation.name.asc())
    ).all()
    return [to_automation_read(db, item) for item in automations]


def to_run_read(run: AutomationRun) -> AutomationRunRead:
    return AutomationRunRead(
        id=run.id,
        automation_id=run.automation_id,
        automation_name=run.automation.name if run.automation is not None else None,
        lead_id=run.lead_id,
        lead_name=run.lead.name if run.lead is not None else None,
        trigger=AutomationTrigger(run.trigger),
        status=RunStatus(run.status),
        attempt_count=run.attempt_count,
        skip_reason=run.skip_reason,
        error_code=run.error_code,
        error_message=run.error_message,
        started_at=run.started_at,
        finished_at=run.finished_at,
        created_at=run.created_at,
    )


def list_runs(
    db: Session,
    organization_id: UUID,
    *,
    automation_id: UUID | None,
    statuses: list[str] | None,
    lead_id: UUID | None,
    from_: date | None,
    to: date | None,
    sort: str | None,
    page: int,
    page_size: int,
    timezone_name: str,
) -> Page[AutomationRunRead]:
    conditions: list[Any] = [AutomationRun.organization_id == organization_id]
    if automation_id is not None:
        conditions.append(AutomationRun.automation_id == automation_id)
    if statuses:
        conditions.append(AutomationRun.status.in_(statuses))
    if lead_id is not None:
        conditions.append(AutomationRun.lead_id == lead_id)
    start, end = _date_range(
        from_=from_, to=to, timezone_name=timezone_name
    )
    if start is not None:
        conditions.append(AutomationRun.created_at >= start)
    if end is not None:
        conditions.append(AutomationRun.created_at < end)

    total = int(
        db.scalar(
            select(func.count()).select_from(AutomationRun).where(*conditions)
        )
        or 0
    )
    column, direction = _validate_sort(
        sort, RUN_SORT_COLUMNS, default="created_at:desc"
    )
    order = column.asc() if direction == "asc" else column.desc()
    runs = db.scalars(
        select(AutomationRun)
        .where(*conditions)
        .order_by(order, AutomationRun.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .options(
            selectinload(AutomationRun.automation),
            selectinload(AutomationRun.lead),
        )
    ).all()
    total_pages = ceil(total / page_size) if total else 0
    return Page[AutomationRunRead](
        items=[to_run_read(item) for item in runs],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


def to_notification_read(notification: Notification) -> NotificationRead:
    return NotificationRead(
        id=notification.id,
        lead_id=notification.lead_id,
        automation_run_id=notification.automation_run_id,
        channel="email",
        recipient=notification.recipient,
        subject=notification.subject,
        status=NotificationStatus(notification.status),
        provider=notification.provider,
        error_message=notification.error_message,
        sent_at=notification.sent_at,
        created_at=notification.created_at,
    )


def list_notifications(
    db: Session,
    organization_id: UUID,
    *,
    statuses: list[str] | None,
    lead_id: UUID | None,
    from_: date | None,
    to: date | None,
    sort: str | None,
    page: int,
    page_size: int,
    timezone_name: str,
) -> Page[NotificationRead]:
    conditions: list[Any] = [Notification.organization_id == organization_id]
    if statuses:
        conditions.append(Notification.status.in_(statuses))
    if lead_id is not None:
        conditions.append(Notification.lead_id == lead_id)
    start, end = _date_range(
        from_=from_, to=to, timezone_name=timezone_name
    )
    if start is not None:
        conditions.append(Notification.created_at >= start)
    if end is not None:
        conditions.append(Notification.created_at < end)

    total = int(
        db.scalar(
            select(func.count()).select_from(Notification).where(*conditions)
        )
        or 0
    )
    column, direction = _validate_sort(
        sort, NOTIFICATION_SORT_COLUMNS, default="created_at:desc"
    )
    order = column.asc() if direction == "asc" else column.desc()
    notifications = db.scalars(
        select(Notification)
        .where(*conditions)
        .order_by(order, Notification.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .options(selectinload(Notification.lead))
    ).all()
    total_pages = ceil(total / page_size) if total else 0
    return Page[NotificationRead](
        items=[to_notification_read(item) for item in notifications],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


__all__ = [
    "DEFAULT_AUTOMATIONS",
    "ENABLED_BY_DEFAULT",
    "TEMPLATE_VARIABLES",
    "enqueue_follow_up_due_runs",
    "enqueue_inactive_lead_runs",
    "enqueue_lead_created_runs",
    "enqueue_status_changed_runs",
    "get_automation",
    "list_automations",
    "list_notifications",
    "list_runs",
    "provision_default_automations",
    "to_automation_read",
    "to_notification_read",
    "to_run_read",
    "update_automation",
    "validate_config",
    "validate_template",
]
