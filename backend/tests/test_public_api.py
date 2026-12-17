"""Public enquiry form: isolation, duplicate merge, honeypot and limits."""

from __future__ import annotations

from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.models.activity import Activity
from app.models.enums import ActivityType
from app.models.lead import Lead
from app.models.organization import Organization


def _form_key(app: FastAPI, organization_id: str) -> str:
    with app.state.session_factory() as db:
        organization = db.get(Organization, UUID(organization_id))
        assert organization is not None
        return organization.public_form_key


def _enquiry(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Riya Sharma",
        "email": "riya@example.com",
        "phone": "+919876543210",
        "course_interest": "JEE",
        "preferred_contact_method": "whatsapp",
        "message": "Weekend batches?",
        "honeypot": "",
    }
    payload.update(overrides)
    return payload


def test_public_form_returns_no_internal_identifiers(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    form_key = _form_key(app, user.organization_id)

    response = client.get(f"/api/v1/public/forms/{form_key}")

    assert response.status_code == 200
    body = response.json()
    assert body["organization"] == {"display_name": "Verma Academy"}
    assert body["course_suggestions"]
    assert body["intro"]
    serialized = str(body)
    assert user.organization_id not in serialized
    assert form_key not in serialized


def test_unknown_form_key_is_404(client: TestClient) -> None:
    assert client.get("/api/v1/public/forms/unknown-key").status_code == 404
    response = client.post(
        "/api/v1/public/forms/unknown-key/enquiries", json=_enquiry()
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_enquiry_creates_lead_without_owner_and_records_activity(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    form_key = _form_key(app, user.organization_id)

    response = client.post(
        f"/api/v1/public/forms/{form_key}/enquiries", json=_enquiry()
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["reference"].startswith("LF-")
    assert body["duplicate"] is False
    assert "lead_id" not in body

    with app.state.session_factory() as db:
        lead = db.scalar(select(Lead).where(Lead.organization_id == UUID(user.organization_id)))
        assert lead is not None
        assert lead.source == "website_form"
        assert lead.status == "new"
        assert lead.owner_id is None
        assert lead.enquiry_count == 1
        assert lead.email == "riya@example.com"
        activity = db.scalar(select(Activity).where(Activity.lead_id == lead.id))
        assert activity is not None
        assert activity.actor_type == "system"
        assert activity.type == ActivityType.LEAD_CREATED.value


def test_duplicate_enquiry_merges_within_window(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    form_key = _form_key(app, user.organization_id)

    first = client.post(
        f"/api/v1/public/forms/{form_key}/enquiries", json=_enquiry()
    )
    second = client.post(
        f"/api/v1/public/forms/{form_key}/enquiries",
        json=_enquiry(message="Second question", course_interest="NEET"),
    )

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["duplicate"] is True

    with app.state.session_factory() as db:
        leads = db.scalars(select(Lead)).all()
        assert len(leads) == 1
        assert leads[0].enquiry_count == 2
        # An unauthenticated duplicate must not rewrite stored content; the new
        # values stay in the activity trail for a human to review.
        assert leads[0].message == "Weekend batches?"
        assert leads[0].course_interest == "JEE"
        duplicate_activity = db.scalar(
            select(Activity).where(
                Activity.type == ActivityType.DUPLICATE_ENQUIRY.value
            )
        )
        assert duplicate_activity is not None
        assert duplicate_activity.metadata_["message"] == "Second question"
        assert duplicate_activity.metadata_["course_interest"] == "NEET"


def test_honeypot_returns_receipt_and_creates_nothing(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    form_key = _form_key(app, user.organization_id)

    response = client.post(
        f"/api/v1/public/forms/{form_key}/enquiries",
        json=_enquiry(honeypot="http://spam.example"),
    )

    assert response.status_code == 201
    assert response.json()["reference"].startswith("LF-")
    with app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Lead)) == 0


def test_enquiry_requires_a_contact_detail(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    form_key = _form_key(app, user.organization_id)

    response = client.post(
        f"/api/v1/public/forms/{form_key}/enquiries",
        json=_enquiry(email=None, phone=None),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_public_enquiry_rate_limit(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    form_key = _form_key(app, user.organization_id)

    for index in range(5):
        allowed = client.post(
            f"/api/v1/public/forms/{form_key}/enquiries",
            json=_enquiry(email=f"rate{index}@example.com"),
        )
        assert allowed.status_code == 201

    limited = client.post(
        f"/api/v1/public/forms/{form_key}/enquiries",
        json=_enquiry(email="rate-blocked@example.com"),
    )
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"
