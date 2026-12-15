"""Pydantic contract validation."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas import (
    ActivityCreate,
    ActivityRead,
    AIStatusRead,
    AutomationCreate,
    ErrorEnvelope,
    FollowUpCreate,
    LeadCreate,
    LeadUpdate,
    NoteCreate,
    OrganizationCreate,
    Page,
    UserCreate,
)


def test_lead_create_requires_a_contact_method() -> None:
    with pytest.raises(ValidationError, match="email address or a phone number"):
        LeadCreate(name="No Contact")


def test_lead_create_normalises_email_and_text() -> None:
    lead = LeadCreate(
        name="  Rahul Sharma  ",
        email="  Rahul@Example.COM ",
        message="  Please call me.  ",
    )

    assert lead.name == "Rahul Sharma"
    assert lead.email == "rahul@example.com"
    assert lead.message == "Please call me."
    assert lead.source.value == "website_form"
    assert lead.priority.value == "medium"


@pytest.mark.parametrize("phone", ["abc", "12", "+1 23", "phone:9999999999"])
def test_lead_create_rejects_invalid_phone(phone: str) -> None:
    with pytest.raises(ValidationError):
        LeadCreate(name="Rahul", phone=phone, email="rahul@example.com")


def test_lead_create_rejects_unknown_source() -> None:
    with pytest.raises(ValidationError):
        LeadCreate(name="Rahul", email="r@example.com", source="carrier_pigeon")


def test_lead_update_allows_partial_fields() -> None:
    update = LeadUpdate(status="contacted")

    assert update.status.value == "contacted"
    assert update.name is None


def test_lead_update_cannot_remove_the_last_contact_method() -> None:
    with pytest.raises(ValidationError, match="must keep"):
        LeadUpdate(email=None, phone=None)


def test_user_create_validates_email_and_password() -> None:
    user = UserCreate(
        name="Asha",
        email=" ASHA@Example.com ",
        password="supersecret1",
    )

    assert user.email == "asha@example.com"


@pytest.mark.parametrize("password", ["short1", "allletters", "1234567890"])
def test_user_create_rejects_weak_passwords(password: str) -> None:
    with pytest.raises(ValidationError):
        UserCreate(name="Asha", email="asha@example.com", password=password)


def test_user_create_rejects_invalid_email() -> None:
    with pytest.raises(ValidationError):
        UserCreate(name="Asha", email="not-an-email", password="supersecret1")


def test_organization_create_normalises_optional_fields() -> None:
    organization = OrganizationCreate(
        name="Verma Academy",
        display_name="   ",
        notify_email=" Owner@Verma.Example ",
    )

    assert organization.display_name is None
    assert organization.notify_email == "owner@verma.example"
    assert organization.timezone == "Asia/Kolkata"


def test_organization_create_rejects_invalid_timezone() -> None:
    with pytest.raises(ValidationError, match="IANA timezone"):
        OrganizationCreate(name="Verma Academy", timezone="Asia Kolkata")


def test_follow_up_create_converts_naive_datetimes_to_utc() -> None:
    follow_up = FollowUpCreate(
        lead_id=uuid4(),
        due_at=datetime(2026, 1, 15, 9, 30),
        notes="  Send syllabus.  ",
    )

    assert follow_up.due_at.tzinfo == UTC
    assert follow_up.notes == "Send syllabus."


def test_follow_up_create_blank_notes_become_none() -> None:
    follow_up = FollowUpCreate(
        lead_id=uuid4(),
        due_at=datetime(2026, 1, 15, 9, 30, tzinfo=UTC),
        notes="   ",
    )

    assert follow_up.notes is None


def test_note_rejects_whitespace_only_body() -> None:
    with pytest.raises(ValidationError):
        NoteCreate(body="    ")


def test_activity_create_requires_a_consistent_actor() -> None:
    activity = ActivityCreate(
        actor_type="system",
        actor_label="Public form",
        type="lead_created",
        summary="New lead captured.",
    )
    assert activity.actor_label == "Public form"

    with pytest.raises(ValidationError, match="actor_user_id"):
        ActivityCreate(
            actor_type="system",
            actor_user_id=uuid4(),
            actor_label="Public form",
            type="lead_created",
            summary="New lead captured.",
        )

    with pytest.raises(ValidationError, match="actor_user_id"):
        ActivityCreate(
            actor_type="user",
            type="lead_created",
            summary="New lead captured.",
        )

    with pytest.raises(ValidationError, match="actor_label"):
        ActivityCreate(
            actor_type="automation",
            type="automation_run",
            summary="Automation ran.",
        )


def test_activity_read_accepts_the_metadata_alias() -> None:
    activity = ActivityRead.model_validate(
        {
            "id": uuid4(),
            "lead_id": None,
            "actor": {"type": "system", "label": "Public form"},
            "type": "lead_created",
            "summary": "New lead captured.",
            "metadata_": {"source": "website"},
            "created_at": datetime(2026, 1, 15, tzinfo=UTC),
        }
    )

    assert activity.metadata == {"source": "website"}
    assert activity.model_dump(by_alias=True)["metadata"] == {"source": "website"}


def test_automation_create_enforces_the_key_contract() -> None:
    automation = AutomationCreate(
        key="new_lead_acknowledgement",
        name="Acknowledge new lead",
        trigger="lead_created",
        action_type="send_email",
    )
    assert automation.is_enabled is True

    with pytest.raises(ValidationError, match="must use trigger"):
        AutomationCreate(
            key="new_lead_acknowledgement",
            name="Wrong trigger",
            trigger="follow_up_due",
            action_type="send_email",
        )

    with pytest.raises(ValidationError, match="must use action_type"):
        AutomationCreate(
            key="inactive_lead_detection",
            name="Wrong action",
            trigger="lead_inactive",
            action_type="send_email",
        )


def test_page_bounds_are_enforced() -> None:
    page = Page[int](items=[1, 2], page=1, page_size=2, total=2, total_pages=1)
    assert page.items == [1, 2]

    with pytest.raises(ValidationError):
        Page[int](items=[], page=0, page_size=2, total=0, total_pages=0)

    with pytest.raises(ValidationError):
        Page[int](items=[], page=1, page_size=500, total=0, total_pages=0)


def test_error_envelope_shape() -> None:
    envelope = ErrorEnvelope.model_validate(
        {
            "error": {
                "code": "not_found",
                "message": "Lead not found.",
                "details": [{"field": "lead_id", "issue": "Unknown id."}],
                "request_id": "abc",
            }
        }
    )

    assert envelope.error.code == "not_found"
    assert envelope.error.details is not None
    assert envelope.error.details[0].field == "lead_id"


def test_ai_status_reports_unavailable_cleanly() -> None:
    status = AIStatusRead(
        enabled=False,
        reason="No AI provider configured.",
        features=[],
    )

    assert status.enabled is False
    assert status.provider is None


def test_schema_dump_uses_snake_case() -> None:
    lead = LeadCreate(
        name="Rahul",
        email="rahul@example.com",
        course_interest="UPSC",
    )
    payload = lead.model_dump(mode="json", exclude_none=True)

    assert set(payload) == {"name", "email", "course_interest", "source", "priority"}
    assert payload["source"] == "website_form"
