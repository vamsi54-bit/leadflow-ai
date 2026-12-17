"""ORM relationships, defaults and database constraints."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.database.base import Base
from app.database.types import utcnow
from app.models import (
    Activity,
    AISuggestion,
    Automation,
    AutomationRun,
    FollowUp,
    Lead,
    LeadNote,
    Notification,
    Organization,
    PasswordResetToken,
    RateLimitEvent,
    User,
    UserSession,
)
from tests.conftest import DatabaseHarness


def _org() -> Organization:
    return Organization(
        name="Verma Academy",
        slug="verma-academy",
        public_form_key="pfk-verma",
        notify_email="owner@verma.example",
    )


def _user(org: Organization) -> User:
    return User(
        organization=org,
        name="Asha Verma",
        email="asha@verma.example",
        password_hash="$2b$12$" + "x" * 53,
    )


def _lead(org: Organization, owner: User | None = None) -> Lead:
    return Lead(
        organization=org,
        owner=owner,
        name="Rahul Sharma",
        email="rahul@example.com",
        phone="+919876543210",
        course_interest="UPSC Foundation",
        preferred_contact_method="phone",
        source="website_form",
        priority="high",
    )


def test_full_model_graph_persists(db: DatabaseHarness) -> None:
    now = utcnow()

    with db.session() as session:
        org = _org()
        user = _user(org)
        lead = _lead(org, owner=user)
        session.add_all([org, user, lead])
        session.flush()

        note = LeadNote(
            organization_id=org.id, lead_id=lead.id, author_id=user.id, body="Called at 4pm."
        )
        follow_up = FollowUp(
            organization_id=org.id,
            lead_id=lead.id,
            assigned_to=user.id,
            created_by=user.id,
            due_at=now + timedelta(days=1),
            notes="Send syllabus.",
        )
        activity = Activity(
            organization_id=org.id,
            lead_id=lead.id,
            actor_type="user",
            actor_user_id=user.id,
            type="note_added",
            summary="Added a note.",
            metadata_={"note_id": "x"},
        )
        automation = Automation(
            organization_id=org.id,
            key="new_lead_acknowledgement",
            name="New lead acknowledgement",
            trigger="lead_created",
            action_type="send_email",
            config={"template": "ack"},
        )
        session.add_all([note, follow_up, activity, automation])
        session.flush()

        run = AutomationRun(
            organization_id=org.id,
            automation_id=automation.id,
            lead_id=lead.id,
            follow_up_id=follow_up.id,
            trigger="lead_created",
            idempotency_key="run-key-1",
            status="succeeded",
            attempt_count=1,
        )
        session.add(run)
        session.flush()

        notification = Notification(
            organization_id=org.id,
            lead_id=lead.id,
            automation_run_id=run.id,
            recipient="rahul@example.com",
            subject="Thanks for your enquiry",
            status="sent",
            sent_at=now,
        )
        suggestion = AISuggestion(
            organization_id=org.id,
            lead_id=lead.id,
            kind="summary",
            input_hash="h" * 64,
            content={"summary": "Interested in UPSC."},
            created_by=user.id,
        )
        user_session = UserSession(
            user_id=user.id,
            organization_id=org.id,
            refresh_token_hash="r" * 64,
            expires_at=now + timedelta(days=7),
        )
        reset = PasswordResetToken(
            user_id=user.id,
            token_hash="p" * 64,
            expires_at=now + timedelta(hours=1),
        )
        rate_event = RateLimitEvent(bucket="enquiry:abc")
        session.add_all(
            [notification, suggestion, user_session, reset, rate_event]
        )
        session.commit()

    with db.session() as session:
        counts = {
            name: session.scalar(select(func.count()).select_from(table))
            for name, table in Base.metadata.tables.items()
        }

    assert counts == {
        "activities": 1,
        "ai_suggestions": 1,
        "automation_runs": 1,
        "automations": 1,
        "email_suppressions": 0,
        "follow_ups": 1,
        "idempotency_keys": 0,
        "lead_notes": 1,
        "leads": 1,
        "notifications": 1,
        "organizations": 1,
        "password_reset_tokens": 1,
        "rate_limit_events": 1,
        "sessions": 1,
        "users": 1,
    }


def test_defaults_are_applied(db: DatabaseHarness) -> None:
    with db.session() as session:
        org = _org()
        lead = Lead(organization=org, name="No status", email="a@example.com")
        session.add_all([org, lead])
        session.commit()
        lead_id = lead.id
        org_id = org.id

    with db.session() as session:
        loaded = session.get(Lead, lead_id)
        loaded_org = session.get(Organization, org_id)

    assert loaded.status == "new"
    assert loaded.priority == "medium"
    assert loaded.source == "website_form"
    assert loaded.enquiry_count == 1
    assert loaded.last_activity_at.tzinfo == UTC
    assert loaded_org.timezone == "Asia/Kolkata"
    assert loaded_org.is_demo is False
    assert isinstance(loaded.id, UUID)


def test_lead_requires_email_or_phone(db: DatabaseHarness) -> None:
    with db.session() as session:
        org = _org()
        session.add(org)
        session.flush()
        session.add(Lead(organization_id=org.id, name="No Contact"))
        with pytest.raises(IntegrityError):
            session.commit()


def test_lead_status_check_constraint(db: DatabaseHarness) -> None:
    with db.session() as session:
        org = _org()
        session.add(org)
        session.flush()
        session.add(
            Lead(
                organization_id=org.id,
                name="Bad Status",
                email="bad@example.com",
                status="pending",
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_lead_enquiry_count_must_be_positive(db: DatabaseHarness) -> None:
    with db.session() as session:
        org = _org()
        session.add(org)
        session.flush()
        session.add(
            Lead(
                organization_id=org.id,
                name="Zero Enquiries",
                email="zero@example.com",
                enquiry_count=0,
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_user_email_is_unique(db: DatabaseHarness) -> None:
    with db.session() as session:
        org = _org()
        session.add(org)
        session.flush()
        session.add_all(
            [
                User(
                    organization_id=org.id,
                    name="One",
                    email="same@example.com",
                    password_hash="hash-one",
                ),
                User(
                    organization_id=org.id,
                    name="Two",
                    email="same@example.com",
                    password_hash="hash-two",
                ),
            ]
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_completed_follow_up_requires_timestamp(db: DatabaseHarness) -> None:
    with db.session() as session:
        org = _org()
        lead = _lead(org)
        session.add_all([org, lead])
        session.flush()
        session.add(
            FollowUp(
                organization_id=org.id,
                lead_id=lead.id,
                due_at=utcnow(),
                status="completed",
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_automation_key_is_unique_per_organization(db: DatabaseHarness) -> None:
    with db.session() as session:
        org = _org()
        session.add(org)
        session.flush()
        session.add_all(
            [
                Automation(
                    organization_id=org.id,
                    key="follow_up_reminder",
                    name="Reminder A",
                    trigger="follow_up_due",
                    action_type="send_email",
                    config={},
                ),
                Automation(
                    organization_id=org.id,
                    key="follow_up_reminder",
                    name="Reminder B",
                    trigger="follow_up_due",
                    action_type="send_email",
                    config={},
                ),
            ]
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_notification_channel_must_be_email(db: DatabaseHarness) -> None:
    with db.session() as session:
        org = _org()
        session.add(org)
        session.flush()
        session.add(
            Notification(
                organization_id=org.id,
                recipient="x@example.com",
                channel="sms",
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_automation_run_attempt_count_is_bounded(db: DatabaseHarness) -> None:
    with db.session() as session:
        org = _org()
        session.add(org)
        session.flush()
        automation = Automation(
            organization_id=org.id,
            key="owner_new_lead_alert",
            name="Owner alert",
            trigger="lead_created",
            action_type="send_email",
            config={},
        )
        session.add(automation)
        session.flush()
        session.add(
            AutomationRun(
                organization_id=org.id,
                automation_id=automation.id,
                trigger="lead_created",
                idempotency_key="too-many-attempts",
                attempt_count=4,
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_deleting_an_organization_cascades(db: DatabaseHarness) -> None:
    with db.session() as session:
        org = _org()
        user = _user(org)
        lead = _lead(org, owner=user)
        session.add_all([org, user, lead])
        session.commit()
        org_id = org.id

    with db.session() as session:
        org = session.get(Organization, org_id)
        session.delete(org)
        session.commit()

    with db.session() as session:
        for table in ("users", "leads", "lead_notes", "follow_ups", "activities"):
            assert session.scalar(
                select(func.count()).select_from(Base.metadata.tables[table])
            ) == 0


def test_activity_metadata_python_attribute_maps_to_metadata_column(
    db: DatabaseHarness,
) -> None:
    with db.session() as session:
        org = _org()
        session.add(org)
        session.flush()
        session.add(
            Activity(
                organization_id=org.id,
                actor_type="system",
                actor_label="Public form",
                type="lead_created",
                summary="New lead captured.",
                metadata_={"source": "website"},
            )
        )
        session.commit()

    with db.session() as session:
        activity = session.scalar(select(Activity))

    assert activity.metadata_ == {"source": "website"}
    assert "metadata" in Activity.__table__.columns


def test_deleted_lead_is_soft_deleted(db: DatabaseHarness) -> None:
    with db.session() as session:
        org = _org()
        lead = _lead(org)
        session.add_all([org, lead])
        session.commit()
        lead_id = lead.id

    with db.session() as session:
        lead = session.get(Lead, lead_id)
        lead.deleted_at = datetime.now(UTC)
        session.commit()

    with db.session() as session:
        lead = session.get(Lead, lead_id)
        assert lead is not None
        assert lead.deleted_at is not None


def test_unassigned_lead_has_no_owner(db: DatabaseHarness) -> None:
    with db.session() as session:
        org = _org()
        lead = _lead(org)
        session.add_all([org, lead])
        session.commit()
        lead_id = lead.id

    with db.session() as session:
        lead = session.get(Lead, lead_id)
        assert lead.owner_id is None
        assert lead.owner is None


def test_rate_limit_bigint_primary_key_autoincrements(db: DatabaseHarness) -> None:
    with db.session() as session:
        session.add_all([RateLimitEvent(bucket="a"), RateLimitEvent(bucket="b")])
        session.commit()
        ids = session.scalars(select(RateLimitEvent.id)).all()

    assert all(isinstance(value, int) for value in ids)
    assert ids == sorted(ids)
    assert len(set(ids)) == 2


def test_unknown_foreign_key_owner_is_rejected(db: DatabaseHarness) -> None:
    with db.session() as session:
        session.add(
            LeadNote(
                organization_id=uuid4(),
                lead_id=uuid4(),
                body="Orphan note",
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()
