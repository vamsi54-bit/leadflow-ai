"""Automation execution engine.

The engine is deliberately boring and transactional:

1. atomically claim a queued/failed run (conditional UPDATE),
2. resolve the stored lead/organization/follow-up,
3. perform one action (email-style delivery or create a follow-up),
4. write the notification and activity rows,
5. finish the run as succeeded, skipped or failed.

Only one worker can win the claim, so concurrent ticks cannot execute the same
run twice. The idempotency key on the run row prevents a second run being
created for the same business event.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.orm import Session, selectinload, sessionmaker

from app.automation.providers import (
    RECORDED_ONLY_PROVIDER,
    DeliveryResult,
    EmailProvider,
    ProviderError,
    get_email_provider,
)
from app.automation.templates import format_due_at, render_template
from app.core.config import Settings
from app.core.rate_limit import RateLimiter
from app.database.types import utcnow
from app.models.automation import Automation, AutomationRun
from app.models.enums import (
    ActivityType,
    ActorType,
    AutomationKey,
    AutomationTrigger,
    FollowUpStatus,
    LeadStatus,
    NotificationStatus,
    RunStatus,
    UserRole,
)
from app.models.follow_up import FollowUp
from app.models.lead import Lead
from app.models.notification import Notification
from app.models.organization import Organization
from app.models.rate_limit import RateLimitEvent
from app.models.user import User
from app.services.activity import record_activity
from app.services.email_safety import email_send_rules, is_suppressed
from app.services.retention import purge_expired_records

logger = logging.getLogger(__name__)

# 1 min, 5 min, 25 min. The third failed attempt is terminal.
RETRY_BACKOFF = (
    timedelta(minutes=1),
    timedelta(minutes=5),
    timedelta(minutes=25),
)


@dataclass(frozen=True)
class ExecutionSummary:
    selected: int = 0
    succeeded: int = 0
    failed: int = 0
    skipped: int = 0
    already_claimed: int = 0
    not_found: int = 0


@dataclass(frozen=True)
class TickResult:
    recovered: int = 0
    enqueued_follow_ups: int = 0
    enqueued_inactive_leads: int = 0
    pruned_rate_limit_events: int = 0
    purged_records: int = 0
    execution: ExecutionSummary = ExecutionSummary()


def _label(value: str) -> str:
    return value.replace("_", " ").title()


def _load_run(db: Session, run_id: UUID) -> AutomationRun | None:
    return db.scalar(
        select(AutomationRun)
        .where(AutomationRun.id == run_id)
        .options(
            selectinload(AutomationRun.automation),
            selectinload(AutomationRun.follow_up).selectinload(FollowUp.assignee),
            selectinload(AutomationRun.lead).selectinload(Lead.owner),
        )
    )


def _eligible_condition(*, now: datetime, max_attempts: int) -> Any:
    """Rows a worker may attempt right now.

    A freshly queued run is eligible immediately. A failed run is only eligible
    when a retry was scheduled: a non-transient failure leaves ``scheduled_for``
    null and must stay terminal instead of being retried on every tick. The
    attempt ceiling is enforced here as well as by the database check constraint.
    """

    return and_(
        AutomationRun.attempt_count < max_attempts,
        or_(
            and_(
                AutomationRun.status == RunStatus.QUEUED.value,
                or_(
                    AutomationRun.scheduled_for.is_(None),
                    AutomationRun.scheduled_for <= now,
                ),
            ),
            and_(
                AutomationRun.status == RunStatus.FAILED.value,
                AutomationRun.scheduled_for.is_not(None),
                AutomationRun.scheduled_for <= now,
            ),
        ),
    )


def _claim_run(
    db: Session, run_id: UUID, *, now: datetime, max_attempts: int
) -> bool:
    """Atomically move one eligible run to ``running``.

    Two workers racing for the same row both execute this UPDATE; the database
    serialises them and only the first sees ``rowcount == 1``.
    """

    result = db.execute(
        update(AutomationRun)
        .where(
            AutomationRun.id == run_id,
            _eligible_condition(now=now, max_attempts=max_attempts),
        )
        .values(
            status=RunStatus.RUNNING.value,
            attempt_count=AutomationRun.attempt_count + 1,
            started_at=now,
            finished_at=None,
            skip_reason=None,
            error_code=None,
            error_message=None,
        )
        .execution_options(synchronize_session=False)
    )
    db.commit()
    # The conditional UPDATE bypasses the identity map. Expire so the caller
    # reloads the claimed row (status=running, incremented attempt_count)
    # instead of acting on pre-claim values.
    db.expire_all()
    return int(result.rowcount or 0) == 1


def _finish(
    db: Session,
    run: AutomationRun,
    status: RunStatus,
    *,
    now: datetime,
    skip_reason: str | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
) -> None:
    run.status = status.value
    run.finished_at = now
    run.skip_reason = skip_reason
    run.error_code = error_code
    run.error_message = (error_message or "")[:500] or None
    run.scheduled_for = None
    db.commit()


def _fail(
    db: Session,
    run: AutomationRun,
    *,
    now: datetime,
    code: str,
    message: str,
    transient: bool,
    max_attempts: int,
) -> None:
    retry_at: datetime | None = None
    if transient and run.attempt_count < max_attempts:
        index = min(max(run.attempt_count - 1, 0), len(RETRY_BACKOFF) - 1)
        retry_at = now + RETRY_BACKOFF[index]

    run.status = RunStatus.FAILED.value
    run.finished_at = now
    run.error_code = code
    run.error_message = (message or "")[:500] or None
    run.scheduled_for = retry_at
    run.skip_reason = None
    db.commit()


def _org_owner(db: Session, organization_id: UUID) -> User | None:
    return db.scalar(
        select(User)
        .where(
            User.organization_id == organization_id,
            User.role == UserRole.OWNER.value,
            User.is_active.is_(True),
        )
        .order_by(User.created_at, User.id)
        .limit(1)
    )


def _resolve_recipient(
    key: AutomationKey,
    *,
    db: Session,
    lead: Lead,
    organization: Organization,
    follow_up: FollowUp | None,
) -> str | None:
    owner = _org_owner(db, organization.id)

    if key is AutomationKey.NEW_LEAD_ACKNOWLEDGEMENT:
        return lead.email
    if key is AutomationKey.OWNER_NEW_LEAD_ALERT:
        return organization.notify_email or (owner.email if owner else None)
    if key is AutomationKey.FOLLOW_UP_REMINDER:
        if follow_up is not None and follow_up.assignee is not None:
            return follow_up.assignee.email
        if lead.owner is not None:
            return lead.owner.email
        return organization.notify_email or (owner.email if owner else None)
    # status_change_notification and any future owner-facing email
    if lead.owner is not None:
        return organization.notify_email or lead.owner.email
    return organization.notify_email or (owner.email if owner else None)


def _template_values(
    *,
    db: Session,
    lead: Lead,
    organization: Organization,
    follow_up: FollowUp | None,
) -> dict[str, Any]:
    owner = lead.owner or _org_owner(db, organization.id)
    status = LeadStatus(lead.status)
    return {
        "lead_name": lead.name,
        "course_interest": lead.course_interest or "",
        "organization_name": organization.display_name or organization.name,
        "owner_name": owner.name if owner is not None else "",
        "follow_up_due": format_due_at(follow_up.due_at if follow_up else None),
        "status": _label(status.value),
        "from_status": _label(status.value),
        "to_status": _label(status.value),
    }


def _store_notification(
    db: Session,
    *,
    run: AutomationRun,
    lead_id: UUID | None,
    recipient: str,
    subject: str,
    body: str,
    result: DeliveryResult,
    now: datetime,
) -> Notification:
    notification = Notification(
        organization_id=run.organization_id,
        lead_id=lead_id,
        automation_run_id=run.id,
        channel="email",
        recipient=recipient,
        subject=(subject or "")[:200] or None,
        body_preview=(body or "")[:500] or None,
        status=result.status.value,
        provider=result.provider,
        provider_message_id=result.provider_message_id,
        error_message=(result.error_message or "")[:500] or None,
        sent_at=now if result.status is NotificationStatus.SENT else None,
    )
    db.add(notification)
    db.flush()
    return notification


def _record_delivery_activity(
    db: Session,
    *,
    run: AutomationRun,
    automation: Automation,
    lead: Lead,
    result: DeliveryResult,
    now: datetime,
) -> None:
    if result.status is NotificationStatus.SENT:
        activity_type = ActivityType.NOTIFICATION_SENT
        summary = f"Notification sent for '{automation.name}'."
    elif result.status is NotificationStatus.FAILED:
        activity_type = ActivityType.NOTIFICATION_FAILED
        summary = f"Notification failed for '{automation.name}'."
    elif result.status is NotificationStatus.SUPPRESSED:
        activity_type = ActivityType.AUTOMATION_RUN
        summary = (
            f"Notification for '{automation.name}' was suppressed by the "
            "recipient list or a daily sending cap."
        )
    else:
        activity_type = ActivityType.AUTOMATION_RUN
        summary = (
            f"Automation '{automation.name}' recorded a log-only delivery; "
            "nothing was transmitted."
        )

    record_activity(
        db,
        organization_id=run.organization_id,
        lead_id=lead.id,
        activity_type=activity_type,
        summary=summary,
        actor_type=ActorType.AUTOMATION,
        actor_label=automation.name,
        metadata={
            "run_id": str(run.id),
            "automation_key": automation.key,
            "notification_status": result.status.value,
            "provider": result.provider,
        },
    )
    lead.last_activity_at = now


def _send_email(
    db: Session,
    run: AutomationRun,
    automation: Automation,
    lead: Lead,
    organization: Organization,
    *,
    provider: EmailProvider,
    now: datetime,
    settings: Settings,
) -> str:
    key = AutomationKey(automation.key)
    follow_up = run.follow_up
    recipient = _resolve_recipient(
        key,
        db=db,
        lead=lead,
        organization=organization,
        follow_up=follow_up,
    )
    if not recipient:
        _finish(
            db,
            run,
            RunStatus.SKIPPED,
            now=now,
            skip_reason="no_recipient",
        )
        return "skipped"

    if is_suppressed(db, run.organization_id, recipient):
        _store_notification(
            db,
            run=run,
            lead_id=lead.id,
            recipient=recipient,
            subject="",
            body="",
            result=DeliveryResult(
                status=NotificationStatus.SUPPRESSED,
                provider=provider.name,
                error_message="This recipient is on the suppression list.",
            ),
            now=now,
        )
        _record_delivery_activity(
            db,
            run=run,
            automation=automation,
            lead=lead,
            result=DeliveryResult(
                status=NotificationStatus.SUPPRESSED,
                provider=provider.name,
            ),
            now=now,
        )
        _finish(
            db,
            run,
            RunStatus.SKIPPED,
            now=now,
            skip_reason="recipient_suppressed",
        )
        return "skipped"

    # Daily caps apply to real transmission. Recorded-only mode already sends
    # nothing, so it must not consume production email quota.
    if provider.name != RECORDED_ONLY_PROVIDER:
        limiter = RateLimiter(sessionmaker(bind=db.get_bind()))
        decision = limiter.consume_many_in_session(
            db,
            email_send_rules(
                settings,
                organization_id=run.organization_id,
                recipient=recipient,
            ),
        )
        if not decision.allowed:
            _store_notification(
                db,
                run=run,
                lead_id=lead.id,
                recipient=recipient,
                subject="",
                body="",
                result=DeliveryResult(
                    status=NotificationStatus.SUPPRESSED,
                    provider=provider.name,
                    error_message="A daily email sending cap has been reached.",
                ),
                now=now,
            )
            _record_delivery_activity(
                db,
                run=run,
                automation=automation,
                lead=lead,
                result=DeliveryResult(
                    status=NotificationStatus.SUPPRESSED,
                    provider=provider.name,
                ),
                now=now,
            )
            _finish(
                db,
                run,
                RunStatus.SKIPPED,
                now=now,
                skip_reason="email_rate_limited",
            )
            return "skipped"
        # Release the advisory/write lock before the provider network call.
        db.commit()

    config = automation.config or {}
    values = _template_values(
        db=db, lead=lead, organization=organization, follow_up=follow_up
    )
    subject = render_template(
        str(config.get("subject_template", "")), values, html_escape=False
    )
    body = render_template(
        str(config.get("body_template", "")), values, html_escape=True
    )

    try:
        result = provider.send(recipient, subject, body)
    except ProviderError as exc:
        _store_notification(
            db,
            run=run,
            lead_id=lead.id,
            recipient=recipient,
            subject=subject,
            body=body,
            result=DeliveryResult(
                status=NotificationStatus.FAILED,
                provider=provider.name,
                error_message=exc.message,
            ),
            now=now,
        )
        record_activity(
            db,
            organization_id=run.organization_id,
            lead_id=lead.id,
            activity_type=ActivityType.NOTIFICATION_FAILED,
            summary=f"Notification failed for '{automation.name}'.",
            actor_type=ActorType.AUTOMATION,
            actor_label=automation.name,
            metadata={
                "run_id": str(run.id),
                "error_code": exc.code,
                "provider": provider.name,
            },
        )
        _fail(
            db,
            run,
            now=now,
            code=exc.code,
            message=exc.message,
            transient=exc.transient,
            max_attempts=settings.automation_max_attempts,
        )
        return "failed"

    _store_notification(
        db,
        run=run,
        lead_id=lead.id,
        recipient=recipient,
        subject=subject,
        body=body,
        result=result,
        now=now,
    )
    _record_delivery_activity(
        db, run=run, automation=automation, lead=lead, result=result, now=now
    )

    if result.status is NotificationStatus.FAILED:
        _fail(
            db,
            run,
            now=now,
            code="provider_rejected",
            message=result.error_message or "The provider rejected the message.",
            transient=result.transient,
            max_attempts=settings.automation_max_attempts,
        )
        return "failed"

    _finish(db, run, RunStatus.SUCCEEDED, now=now)
    return "succeeded"


def _create_follow_up_action(
    db: Session,
    run: AutomationRun,
    automation: Automation,
    lead: Lead,
    organization: Organization,
    *,
    now: datetime,
) -> str:
    config = automation.config or {}
    days = int(config.get("inactive_after_days", 7))
    due_in_days = int(config.get("due_in_days", 1))

    if lead.last_activity_at > now - timedelta(days=days):
        _finish(
            db,
            run,
            RunStatus.SKIPPED,
            now=now,
            skip_reason="not_inactive",
        )
        return "skipped"

    existing = db.scalar(
        select(FollowUp.id).where(
            FollowUp.lead_id == lead.id,
            FollowUp.organization_id == organization.id,
            FollowUp.status == FollowUpStatus.PENDING.value,
        )
    )
    if existing is not None:
        _finish(
            db,
            run,
            RunStatus.SKIPPED,
            now=now,
            skip_reason="existing_pending_follow_up",
        )
        return "skipped"

    values = _template_values(
        db=db, lead=lead, organization=organization, follow_up=None
    )
    notes = render_template(
        str(config.get("notes_template", "")), values, html_escape=True
    )
    due_at = now + timedelta(days=due_in_days)
    follow_up = FollowUp(
        organization_id=organization.id,
        lead_id=lead.id,
        assigned_to=lead.owner_id,
        notes=notes or None,
        due_at=due_at,
        status=FollowUpStatus.PENDING.value,
        created_by=None,
    )
    db.add(follow_up)
    db.flush()
    run.follow_up_id = follow_up.id

    record_activity(
        db,
        organization_id=organization.id,
        lead_id=lead.id,
        activity_type=ActivityType.FOLLOW_UP_SCHEDULED,
        summary=f"Inactive-lead automation scheduled a follow-up for {due_at.isoformat()}.",
        actor_type=ActorType.AUTOMATION,
        actor_label=automation.name,
        metadata={
            "run_id": str(run.id),
            "follow_up_id": str(follow_up.id),
            "due_at": due_at.isoformat(),
        },
    )

    recipient = organization.notify_email
    if recipient is None:
        owner = _org_owner(db, organization.id)
        recipient = owner.email if owner is not None else None
    if recipient:
        subject = f"Inactive lead: {lead.name}"
        body = (
            f"A re-engagement follow-up for {lead.name} was created and is due "
            f"{format_due_at(due_at)}."
        )
        _store_notification(
            db,
            run=run,
            lead_id=lead.id,
            recipient=recipient,
            subject=subject,
            body=body,
            result=DeliveryResult(
                status=NotificationStatus.LOGGED,
                provider=RECORDED_ONLY_PROVIDER,
            ),
            now=now,
        )
        record_activity(
            db,
            organization_id=organization.id,
            lead_id=lead.id,
            activity_type=ActivityType.AUTOMATION_RUN,
            summary=(
                f"Inactive-lead alert for '{automation.name}' was recorded; "
                "nothing was transmitted."
            ),
            actor_type=ActorType.AUTOMATION,
            actor_label=automation.name,
            metadata={
                "run_id": str(run.id),
                "notification_status": NotificationStatus.LOGGED.value,
                "provider": RECORDED_ONLY_PROVIDER,
            },
        )

    lead.last_activity_at = now
    _finish(db, run, RunStatus.SUCCEEDED, now=now)
    return "succeeded"


def _run_action(
    db: Session,
    run: AutomationRun,
    *,
    provider: EmailProvider,
    now: datetime,
    settings: Settings,
) -> str:
    automation = run.automation
    if automation is None:
        _finish(
            db, run, RunStatus.SKIPPED, now=now, skip_reason="automation_missing"
        )
        return "skipped"
    if not automation.is_enabled:
        _finish(db, run, RunStatus.SKIPPED, now=now, skip_reason="disabled")
        return "skipped"

    organization = db.get(Organization, run.organization_id)
    if organization is None:
        _finish(
            db,
            run,
            RunStatus.FAILED,
            now=now,
            error_code="organization_missing",
            error_message="The workspace no longer exists.",
        )
        return "failed"

    lead = run.lead
    if lead is None or lead.deleted_at is not None:
        _finish(
            db, run, RunStatus.SKIPPED, now=now, skip_reason="lead_deleted"
        )
        return "skipped"

    trigger = AutomationTrigger(automation.trigger)

    if (
        trigger is not AutomationTrigger.LEAD_STATUS_CHANGED
        and LeadStatus(lead.status) is LeadStatus.ARCHIVED
    ):
        _finish(
            db, run, RunStatus.SKIPPED, now=now, skip_reason="lead_archived"
        )
        return "skipped"

    if trigger is AutomationTrigger.LEAD_CREATED:
        return _send_email(
            db,
            run,
            automation,
            lead,
            organization,
            provider=provider,
            now=now,
            settings=settings,
        )

    if trigger is AutomationTrigger.LEAD_STATUS_CHANGED:
        notify_on = (automation.config or {}).get("notify_on") or []
        if lead.status not in notify_on:
            _finish(
                db, run, RunStatus.SKIPPED, now=now, skip_reason="not_applicable"
            )
            return "skipped"
        return _send_email(
            db,
            run,
            automation,
            lead,
            organization,
            provider=provider,
            now=now,
            settings=settings,
        )

    if trigger is AutomationTrigger.FOLLOW_UP_DUE:
        follow_up = run.follow_up
        if follow_up is None:
            _finish(
                db,
                run,
                RunStatus.SKIPPED,
                now=now,
                skip_reason="follow_up_missing",
            )
            return "skipped"
        if FollowUpStatus(follow_up.status) is not FollowUpStatus.PENDING:
            _finish(
                db,
                run,
                RunStatus.SKIPPED,
                now=now,
                skip_reason="follow_up_closed",
            )
            return "skipped"
        if follow_up.due_at > now:
            _finish(
                db,
                run,
                RunStatus.SKIPPED,
                now=now,
                skip_reason="follow_up_rescheduled",
            )
            return "skipped"

        max_reminders = int((automation.config or {}).get("max_reminders", 2))
        sent = int(
            db.scalar(
                select(func.count())
                .select_from(AutomationRun)
                .where(
                    AutomationRun.automation_id == automation.id,
                    AutomationRun.follow_up_id == follow_up.id,
                    AutomationRun.status == RunStatus.SUCCEEDED.value,
                )
            )
            or 0
        )
        if sent >= max_reminders:
            _finish(
                db, run, RunStatus.SKIPPED, now=now, skip_reason="max_reminders"
            )
            return "skipped"
        return _send_email(
            db,
            run,
            automation,
            lead,
            organization,
            provider=provider,
            now=now,
            settings=settings,
        )

    if trigger is AutomationTrigger.LEAD_INACTIVE:
        return _create_follow_up_action(
            db, run, automation, lead, organization, now=now
        )

    _finish(
        db,
        run,
        RunStatus.FAILED,
        now=now,
        error_code="unsupported_trigger",
        error_message="This trigger is not supported by the engine.",
    )
    return "failed"


def execute_run(
    session_factory: sessionmaker[Session],
    run_id: UUID,
    settings: Settings,
    *,
    provider: EmailProvider | None = None,
    now: datetime | None = None,
) -> str:
    """Execute one run. Returns an outcome string for tests and summaries."""

    moment = now or utcnow()
    email_provider = provider or get_email_provider(settings)
    db = session_factory()
    try:
        run = _load_run(db, run_id)
        if run is None:
            return "not_found"
        if run.status not in {RunStatus.QUEUED.value, RunStatus.FAILED.value}:
            return "already_claimed"
        if not _claim_run(
            db,
            run_id,
            now=moment,
            max_attempts=settings.automation_max_attempts,
        ):
            return "already_claimed"

        run = _load_run(db, run_id)
        if run is None:  # pragma: no cover - deleted between claim and load
            return "not_found"
        try:
            return _run_action(
                db,
                run,
                provider=email_provider,
                now=moment,
                settings=settings,
            )
        except Exception:
            db.rollback()
            logger.exception("Automation run %s failed unexpectedly", run_id)
            run = _load_run(db, run_id)
            if run is not None:
                _fail(
                    db,
                    run,
                    now=moment,
                    code="internal_error",
                    message="Unexpected execution error.",
                    transient=False,
                    max_attempts=settings.automation_max_attempts,
                )
            return "failed"
    finally:
        db.close()


def execute_pending_runs(
    session_factory: sessionmaker[Session],
    settings: Settings,
    *,
    limit: int,
    provider: EmailProvider | None = None,
    now: datetime | None = None,
) -> ExecutionSummary:
    moment = now or utcnow()
    with session_factory() as db:
        run_ids = list(
            db.scalars(
                select(AutomationRun.id)
                .where(
                    _eligible_condition(
                        now=moment,
                        max_attempts=settings.automation_max_attempts,
                    )
                )
                .order_by(AutomationRun.created_at, AutomationRun.id)
                .limit(limit)
            ).all()
        )

    counts = {
        "succeeded": 0,
        "failed": 0,
        "skipped": 0,
        "already_claimed": 0,
        "not_found": 0,
    }
    for run_id in run_ids:
        try:
            outcome = execute_run(
                session_factory,
                run_id,
                settings,
                provider=provider,
                now=moment,
            )
        except Exception:  # pragma: no cover - execute_run isolates its own work
            logger.exception("Could not execute automation run %s", run_id)
            counts["failed"] += 1
            continue
        if outcome in counts:
            counts[outcome] += 1

    return ExecutionSummary(
        selected=len(run_ids),
        succeeded=counts["succeeded"],
        failed=counts["failed"],
        skipped=counts["skipped"],
        already_claimed=counts["already_claimed"],
        not_found=counts["not_found"],
    )


def recover_stale_runs(
    session_factory: sessionmaker[Session],
    settings: Settings,
    *,
    now: datetime | None = None,
) -> int:
    """Re-queue runs whose worker disappeared, or fail exhausted ones."""

    moment = now or utcnow()
    cutoff = moment - timedelta(minutes=settings.scheduler_stale_after_minutes)
    with session_factory() as db:
        exhausted = db.execute(
            update(AutomationRun)
            .where(
                AutomationRun.status == RunStatus.RUNNING.value,
                AutomationRun.started_at.is_not(None),
                AutomationRun.started_at < cutoff,
                AutomationRun.attempt_count >= settings.automation_max_attempts,
            )
            .values(
                status=RunStatus.FAILED.value,
                finished_at=moment,
                error_code="worker_lost",
                error_message="Worker stopped before finishing; retry limit reached.",
                scheduled_for=None,
            )
            .execution_options(synchronize_session=False)
        )
        retryable = db.execute(
            update(AutomationRun)
            .where(
                AutomationRun.status == RunStatus.RUNNING.value,
                AutomationRun.started_at.is_not(None),
                AutomationRun.started_at < cutoff,
                AutomationRun.attempt_count < settings.automation_max_attempts,
            )
            .values(
                status=RunStatus.QUEUED.value,
                started_at=None,
                finished_at=None,
                error_code="worker_lost",
                error_message="Worker stopped before finishing; re-queued.",
                scheduled_for=moment,
            )
            .execution_options(synchronize_session=False)
        )
        db.commit()
        return int(exhausted.rowcount or 0) + int(retryable.rowcount or 0)


def _safe_job(
    session_factory: sessionmaker[Session],
    name: str,
    job: Callable[[Session], int],
) -> int:
    try:
        with session_factory() as db:
            result = job(db)
            db.commit()
            return int(result or 0)
    except Exception:
        logger.exception("Scheduler job %s failed; continuing with the next job", name)
        return 0


def _prune_rate_limits(db: Session, now: datetime) -> int:
    result = db.execute(
        delete(RateLimitEvent).where(
            RateLimitEvent.created_at < now - timedelta(hours=24)
        )
    )
    return int(result.rowcount or 0)


def process_tick(
    session_factory: sessionmaker[Session],
    settings: Settings,
    *,
    provider: EmailProvider | None = None,
    now: datetime | None = None,
) -> TickResult:
    """Run one scheduler tick with per-job error isolation."""

    from app.services.automations import (
        enqueue_follow_up_due_runs,
        enqueue_inactive_lead_runs,
    )

    moment = now or utcnow()
    recovered = 0
    try:
        recovered = recover_stale_runs(session_factory, settings, now=moment)
    except Exception:
        logger.exception("Scheduler job recover_stale_runs failed")

    enqueued_follow_ups = _safe_job(
        session_factory,
        "enqueue_follow_up_due_runs",
        lambda db: enqueue_follow_up_due_runs(
            db, moment, limit=settings.scheduler_batch_size
        ),
    )
    enqueued_inactive = _safe_job(
        session_factory,
        "enqueue_inactive_lead_runs",
        lambda db: enqueue_inactive_lead_runs(
            db, moment, limit=settings.scheduler_batch_size
        ),
    )
    pruned = _safe_job(
        session_factory,
        "prune_rate_limit_events",
        lambda db: _prune_rate_limits(db, moment),
    )
    purged = _safe_job(
        session_factory,
        "purge_expired_records",
        lambda db: purge_expired_records(db, settings, now=moment).total,
    )

    execution = execute_pending_runs(
        session_factory,
        settings,
        limit=settings.scheduler_batch_size,
        provider=provider,
        now=moment,
    )
    return TickResult(
        recovered=recovered,
        enqueued_follow_ups=enqueued_follow_ups,
        enqueued_inactive_leads=enqueued_inactive,
        pruned_rate_limit_events=pruned,
        purged_records=purged,
        execution=execution,
    )


__all__ = [
    "ExecutionSummary",
    "TickResult",
    "execute_pending_runs",
    "execute_run",
    "process_tick",
    "recover_stale_runs",
]
