"""Automation engine: execution, retries, idempotency and delivery records."""

from __future__ import annotations

import threading
from datetime import timedelta
from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.automation.engine import (
    execute_pending_runs,
    execute_run,
    process_tick,
)
from app.automation.providers import DeliveryResult, ProviderError
from app.database.types import utcnow
from app.models.activity import Activity
from app.models.automation import Automation, AutomationRun
from app.models.enums import NotificationStatus
from app.models.follow_up import FollowUp
from app.models.lead import Lead
from app.models.notification import Notification
from app.services.automations import (
    enqueue_follow_up_due_runs,
    enqueue_inactive_lead_runs,
    enqueue_lead_created_runs,
)

LEADS = "/api/v1/leads"
AUTOMATIONS = "/api/v1/automations"
FOLLOW_UPS = "/api/v1/follow-ups"


def _create_lead(
    client: TestClient,
    headers: dict[str, str],
    index: int = 0,
    **overrides: object,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": f"Engine Lead {index}",
        "email": f"engine{index}@example.com",
        "course_interest": "JEE",
        "source": "phone",
    }
    payload.update(overrides)
    response = client.post(LEADS, headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _automations(client: TestClient, headers: dict[str, str]) -> dict[str, dict]:
    response = client.get(AUTOMATIONS, headers=headers)
    assert response.status_code == 200, response.text
    return {item["key"]: item for item in response.json()}


def _enable(
    client: TestClient, headers: dict[str, str], key: str
) -> dict[str, object]:
    automation = _automations(client, headers)[key]
    response = client.patch(
        f"{AUTOMATIONS}/{automation['id']}",
        headers=headers,
        json={"is_enabled": True},
    )
    assert response.status_code == 200, response.text
    return automation


def _queued_run_ids(
    app: FastAPI, *, lead_id: str | None = None, key: str | None = None
) -> list[UUID]:
    with app.state.session_factory() as db:
        statement = select(AutomationRun.id).where(
            AutomationRun.status == "queued"
        )
        if lead_id is not None:
            statement = statement.where(AutomationRun.lead_id == UUID(lead_id))
        if key is not None:
            statement = statement.join(Automation).where(Automation.key == key)
        return list(db.scalars(statement.order_by(AutomationRun.created_at)).all())


def _run(app: FastAPI, run_id: UUID) -> AutomationRun:
    with app.state.session_factory() as db:
        run = db.get(AutomationRun, run_id)
        assert run is not None
        return run


class _BlockingProvider:
    name = "blocking"

    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()

    def send(self, recipient: str, subject: str, body: str) -> DeliveryResult:
        self.started.set()
        assert self.release.wait(timeout=10)
        return DeliveryResult(
            status=NotificationStatus.LOGGED, provider=self.name
        )


class _FailingProvider:
    name = "failing"

    def __init__(self, *, transient: bool = True) -> None:
        self.transient = transient
        self.calls = 0

    def send(self, recipient: str, subject: str, body: str) -> DeliveryResult:
        self.calls += 1
        raise ProviderError(
            "smtp_unavailable",
            "The mail service is unavailable.",
            transient=self.transient,
        )


class _CapturingProvider:
    name = "capturing"

    def __init__(self) -> None:
        self.messages: list[tuple[str, str, str]] = []

    def send(self, recipient: str, subject: str, body: str) -> DeliveryResult:
        self.messages.append((recipient, subject, body))
        return DeliveryResult(
            status=NotificationStatus.LOGGED, provider=self.name
        )


def test_new_lead_runs_execute_and_are_recorded_only(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    lead = _create_lead(client, user.headers)
    run_ids = _queued_run_ids(app, lead_id=str(lead["id"]))
    assert len(run_ids) == 2

    summary = process_tick(app.state.session_factory, app.state.settings)

    assert summary.execution.selected == 2
    assert summary.execution.succeeded == 2
    assert summary.execution.failed == 0

    with app.state.session_factory() as db:
        for run_id in run_ids:
            run = db.get(AutomationRun, run_id)
            assert run.status == "succeeded"
            assert run.attempt_count == 1
            assert run.started_at is not None
            assert run.finished_at is not None
            assert run.finished_at >= run.started_at

        notifications = db.scalars(
            select(Notification).where(
                Notification.lead_id == UUID(str(lead["id"]))
            )
        ).all()
        assert len(notifications) == 2
        assert all(item.status == "logged" for item in notifications)
        assert all(item.provider == "recorded_only" for item in notifications)
        assert all(item.sent_at is None for item in notifications)
        assert {item.subject for item in notifications} == {
            "We received your enquiry",
            f"New enquiry: {lead['name']}",
        }
        assert all(item.body_preview for item in notifications)

        activities = db.scalars(
            select(Activity).where(
                Activity.lead_id == UUID(str(lead["id"])),
                Activity.type == "automation_run",
            )
        ).all()
        assert len(activities) == 2


def test_lead_without_email_skips_the_acknowledgement(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    lead = _create_lead(
        client, user.headers, email=None, phone="+919876543210"
    )

    summary = process_tick(app.state.session_factory, app.state.settings)

    assert summary.execution.succeeded == 1
    assert summary.execution.skipped == 1

    with app.state.session_factory() as db:
        acknowledgement = db.scalar(
            select(AutomationRun)
            .join(Automation)
            .where(
                AutomationRun.lead_id == UUID(str(lead["id"])),
                Automation.key == "new_lead_acknowledgement",
            )
        )
        owner_alert = db.scalar(
            select(AutomationRun)
            .join(Automation)
            .where(
                AutomationRun.lead_id == UUID(str(lead["id"])),
                Automation.key == "owner_new_lead_alert",
            )
        )
        assert acknowledgement.status == "skipped"
        assert acknowledgement.skip_reason == "no_recipient"
        assert owner_alert.status == "succeeded"

        notifications = db.scalars(
            select(Notification).where(
                Notification.lead_id == UUID(str(lead["id"]))
            )
        ).all()
        assert len(notifications) == 1
        assert notifications[0].recipient == user.email


def test_lead_created_enqueue_is_idempotent(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    lead = _create_lead(client, user.headers)

    with app.state.session_factory() as db:
        queued = enqueue_lead_created_runs(
            db, UUID(user.organization_id), UUID(str(lead["id"]))
        )
        db.commit()

    assert queued == 0
    assert len(_queued_run_ids(app, lead_id=str(lead["id"]))) == 2


def test_concurrent_workers_cannot_run_the_same_claim(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    _create_lead(client, user.headers)
    run_ids = _queued_run_ids(app)
    run_id = run_ids[0]

    provider = _BlockingProvider()
    outcomes: dict[str, str] = {}

    def worker() -> None:
        outcomes["worker"] = execute_run(
            app.state.session_factory,
            run_id,
            app.state.settings,
            provider=provider,
        )

    thread = threading.Thread(target=worker)
    thread.start()
    try:
        assert provider.started.wait(timeout=10)
        duplicate = execute_run(
            app.state.session_factory,
            run_id,
            app.state.settings,
            provider=provider,
        )
    finally:
        provider.release.set()
        thread.join(timeout=10)

    assert not thread.is_alive()
    assert outcomes["worker"] == "succeeded"
    assert duplicate == "already_claimed"

    with app.state.session_factory() as db:
        notifications = db.scalars(
            select(Notification).where(Notification.automation_run_id == run_id)
        ).all()
        assert len(notifications) == 1


def test_transient_failure_retries_with_backoff_then_stops(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    _create_lead(client, user.headers)
    run_id = _queued_run_ids(app)[0]
    provider = _FailingProvider(transient=True)
    now = utcnow()

    first = execute_run(
        app.state.session_factory,
        run_id,
        app.state.settings,
        provider=provider,
        now=now,
    )
    assert first == "failed"
    run = _run(app, run_id)
    assert run.status == "failed"
    assert run.attempt_count == 1
    assert run.error_code == "smtp_unavailable"
    assert run.scheduled_for is not None
    assert run.scheduled_for > now

    early = execute_run(
        app.state.session_factory,
        run_id,
        app.state.settings,
        provider=provider,
        now=now + timedelta(seconds=30),
    )
    assert early == "already_claimed"

    second = execute_run(
        app.state.session_factory,
        run_id,
        app.state.settings,
        provider=provider,
        now=now + timedelta(minutes=2),
    )
    assert second == "failed"
    assert _run(app, run_id).attempt_count == 2

    third = execute_run(
        app.state.session_factory,
        run_id,
        app.state.settings,
        provider=provider,
        now=now + timedelta(minutes=8),
    )
    assert third == "failed"
    final = _run(app, run_id)
    assert final.attempt_count == 3
    assert final.scheduled_for is None

    terminal = execute_run(
        app.state.session_factory,
        run_id,
        app.state.settings,
        provider=provider,
        now=now + timedelta(days=1),
    )
    assert terminal == "already_claimed"
    assert provider.calls == 3

    with app.state.session_factory() as db:
        notifications = db.scalars(
            select(Notification).where(Notification.automation_run_id == run_id)
        ).all()
        assert len(notifications) == 3
        assert all(item.status == "failed" for item in notifications)


def test_non_transient_failure_is_not_retried(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    _create_lead(client, user.headers)
    run_id = _queued_run_ids(app)[0]
    provider = _FailingProvider(transient=False)
    now = utcnow()

    first = execute_run(
        app.state.session_factory,
        run_id,
        app.state.settings,
        provider=provider,
        now=now,
    )
    assert first == "failed"
    run = _run(app, run_id)
    assert run.status == "failed"
    assert run.scheduled_for is None

    later = execute_run(
        app.state.session_factory,
        run_id,
        app.state.settings,
        provider=provider,
        now=now + timedelta(days=1),
    )
    assert later == "already_claimed"
    run = _run(app, run_id)
    assert run.attempt_count == 1

    execute_pending_runs(
        app.state.session_factory,
        app.state.settings,
        limit=10,
        provider=provider,
        now=now + timedelta(days=1),
    )
    assert _run(app, run_id).attempt_count == 1


def test_status_change_workflow_only_fires_for_configured_transitions(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    status_automation = _enable(
        client, user.headers, "status_change_notification"
    )
    updated = client.patch(
        f"{AUTOMATIONS}/{status_automation['id']}",
        headers=user.headers,
        json={"config": {"notify_on": ["converted"]}},
    )
    assert updated.status_code == 200
    lead = _create_lead(client, user.headers)

    # Drain the lead_created runs so only status-change runs remain.
    process_tick(app.state.session_factory, app.state.settings)
    assert _queued_run_ids(app, key="status_change_notification") == []

    for target in ("contacted", "qualified"):
        response = client.patch(
            f"{LEADS}/{lead['id']}",
            headers=user.headers,
            json={"status": target},
        )
        assert response.status_code == 200
    assert _queued_run_ids(app, key="status_change_notification") == []

    converted = client.patch(
        f"{LEADS}/{lead['id']}",
        headers=user.headers,
        json={"status": "converted"},
    )
    assert converted.status_code == 200
    run_ids = _queued_run_ids(app, key="status_change_notification")
    assert len(run_ids) == 1

    execute_pending_runs(
        app.state.session_factory, app.state.settings, limit=10
    )

    run = _run(app, run_ids[0])
    assert run.status == "succeeded"
    assert run.trigger == "lead_status_changed"
    with app.state.session_factory() as db:
        notification = db.scalar(
            select(Notification).where(
                Notification.automation_run_id == run_ids[0]
            )
        )
        assert notification is not None
        assert notification.recipient == user.email
        assert notification.status == "logged"
        assert "Converted" in (notification.body_preview or "")


def test_follow_up_reminder_enqueue_execute_and_close_skip(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    _enable(client, user.headers, "follow_up_reminder")
    lead = _create_lead(client, user.headers)
    process_tick(app.state.session_factory, app.state.settings)
    created = client.post(
        FOLLOW_UPS,
        headers=user.headers,
        json={
            "lead_id": lead["id"],
            "due_at": (utcnow() + timedelta(hours=1)).isoformat(),
        },
    )
    assert created.status_code == 201, created.text
    follow_up_id = UUID(created.json()["id"])
    now = utcnow()

    with app.state.session_factory() as db:
        follow_up = db.get(FollowUp, follow_up_id)
        follow_up.due_at = now - timedelta(minutes=1)
        db.commit()
        queued = enqueue_follow_up_due_runs(db, now)
        db.commit()
        assert queued == 1
        assert enqueue_follow_up_due_runs(db, now) == 0
        db.commit()

    summary = execute_pending_runs(
        app.state.session_factory, app.state.settings, limit=10
    )
    assert summary.succeeded == 1

    with app.state.session_factory() as db:
        run = db.scalar(
            select(AutomationRun).where(
                AutomationRun.follow_up_id == follow_up_id,
                AutomationRun.status == "succeeded",
            )
        )
        assert run is not None
        notification = db.scalar(
            select(Notification).where(Notification.automation_run_id == run.id)
        )
        assert notification is not None
        assert notification.recipient == user.email
        assert "Engine Lead 0" in (notification.subject or "")

    # A second reminder for a new due timestamp can still be queued, and the
    # engine refuses to send it once the follow-up is no longer pending.
    with app.state.session_factory() as db:
        follow_up = db.get(FollowUp, follow_up_id)
        follow_up.due_at = now - timedelta(minutes=2)
        db.commit()
        assert enqueue_follow_up_due_runs(db, now) == 1
        db.commit()
        new_run_id = db.scalar(
            select(AutomationRun.id).where(
                AutomationRun.follow_up_id == follow_up_id,
                AutomationRun.status == "queued",
            )
        )
        follow_up.status = "completed"
        follow_up.completed_at = now
        db.commit()

    outcome = execute_run(
        app.state.session_factory, new_run_id, app.state.settings, now=now
    )
    assert outcome == "skipped"
    new_run = _run(app, new_run_id)
    assert new_run.skip_reason == "follow_up_closed"


def test_inactive_lead_detection_creates_follow_up_and_notification(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    _enable(client, user.headers, "inactive_lead_detection")
    lead = _create_lead(client, user.headers)
    process_tick(app.state.session_factory, app.state.settings)
    now = utcnow()

    with app.state.session_factory() as db:
        row = db.get(Lead, UUID(str(lead["id"])))
        row.last_activity_at = now - timedelta(days=10)
        db.commit()
        assert enqueue_inactive_lead_runs(db, now) == 1
        db.commit()
        assert enqueue_inactive_lead_runs(db, now) == 0
        db.commit()

    summary = execute_pending_runs(
        app.state.session_factory, app.state.settings, limit=10
    )
    assert summary.succeeded == 1

    with app.state.session_factory() as db:
        follow_up = db.scalar(
            select(FollowUp).where(FollowUp.lead_id == UUID(str(lead["id"])))
        )
        assert follow_up is not None
        assert follow_up.status == "pending"
        assert follow_up.assigned_to == UUID(user.id)
        assert follow_up.notes == f"Re-engage {lead['name']}"
        assert follow_up.due_at > now
        run = db.scalar(
            select(AutomationRun).where(
                AutomationRun.follow_up_id == follow_up.id,
                AutomationRun.status == "succeeded",
            )
        )
        assert run is not None
        notification = db.scalar(
            select(Notification).where(Notification.automation_run_id == run.id)
        )
        assert notification is not None
        assert notification.recipient == user.email
        assert notification.status == "logged"


def test_inactive_lead_engine_skips_active_or_covered_leads(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    _enable(client, user.headers, "inactive_lead_detection")
    now = utcnow()

    # Not actually inactive by execution time.
    active_lead = _create_lead(client, user.headers, 0)
    with app.state.session_factory() as db:
        lead = db.get(Lead, UUID(str(active_lead["id"])))
        lead.last_activity_at = now - timedelta(days=10)
        db.commit()
        enqueue_inactive_lead_runs(db, now)
        db.commit()
        run = db.scalar(
            select(AutomationRun).where(
                AutomationRun.lead_id == lead.id,
                AutomationRun.status == "queued",
                AutomationRun.trigger == "lead_inactive",
            )
        )
        lead.last_activity_at = now
        db.commit()

    assert (
        execute_run(app.state.session_factory, run.id, app.state.settings, now=now)
        == "skipped"
    )
    assert _run(app, run.id).skip_reason == "not_inactive"

    # A pending follow-up created between enqueue and execution wins.
    covered_lead = _create_lead(client, user.headers, 1)
    with app.state.session_factory() as db:
        lead = db.get(Lead, UUID(str(covered_lead["id"])))
        lead.last_activity_at = now - timedelta(days=10)
        db.commit()
        enqueue_inactive_lead_runs(db, now)
        db.commit()
        run = db.scalar(
            select(AutomationRun).where(
                AutomationRun.lead_id == lead.id,
                AutomationRun.status == "queued",
                AutomationRun.trigger == "lead_inactive",
            )
        )
        db.add(
            FollowUp(
                organization_id=UUID(user.organization_id),
                lead_id=lead.id,
                assigned_to=UUID(user.id),
                due_at=now + timedelta(days=1),
                status="pending",
                created_by=UUID(user.id),
            )
        )
        db.commit()

    assert (
        execute_run(app.state.session_factory, run.id, app.state.settings, now=now)
        == "skipped"
    )
    assert _run(app, run.id).skip_reason == "existing_pending_follow_up"


def test_template_values_are_escaped_in_bodies(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    _create_lead(client, user.headers, name="Riya <b> & Co")
    run_ids = _queued_run_ids(app)
    provider = _CapturingProvider()

    for run_id in run_ids:
        execute_run(
            app.state.session_factory,
            run_id,
            app.state.settings,
            provider=provider,
        )

    ack_body = next(
        body for _, subject, body in provider.messages if subject == "We received your enquiry"
    )
    assert "Riya &lt;b&gt; &amp; Co" in ack_body
    assert "<b>" not in ack_body


def test_skipped_runs_are_not_retried(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    _create_lead(client, user.headers, email=None, phone="+919876543210")

    process_tick(app.state.session_factory, app.state.settings)
    second = process_tick(app.state.session_factory, app.state.settings)

    assert second.execution.selected == 0
