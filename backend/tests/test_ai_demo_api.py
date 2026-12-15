"""AI honesty guarantees and demo reset scoping."""

from __future__ import annotations

from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.models.activity import Activity
from app.models.ai import AISuggestion
from app.models.automation import Automation
from app.models.enums import ActivityType
from app.models.lead import Lead
from app.models.organization import Organization

AI = "/api/v1/ai"


def _lead(client: TestClient, headers: dict[str, str], **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "AI Lead",
        "email": "ai@example.com",
        "course_interest": "JEE",
        "priority": "medium",
    }
    payload.update(overrides)
    response = client.post("/api/v1/leads", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_status_is_explicitly_unavailable(
    client: TestClient, register_user
) -> None:
    user = register_user()
    response = client.get(f"{AI}/status", headers=user.headers)
    assert response.status_code == 200
    body = response.json()
    assert body["enabled"] is False
    assert body["provider"] is None
    assert body["model"] is None
    assert "AI generation is disabled" in body["reason"]
    assert set(body["features"]) == {
        "summary",
        "insights",
        "reply_draft",
        "next_step",
    }


def test_generation_returns_503_and_writes_nothing(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    lead = _lead(client, user.headers)

    response = client.post(
        f"{AI}/leads/{lead['id']}/summary", headers=user.headers
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ai_unavailable"
    with app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(AISuggestion)) == 0


def test_generation_for_another_workspace_is_404(
    client: TestClient, register_user
) -> None:
    owner = register_user()
    other = register_user(
        name="Other Owner", email="other@example.com", organization_name="Other"
    )
    lead = _lead(client, owner.headers)

    response = client.post(
        f"{AI}/leads/{lead['id']}/summary", headers=other.headers
    )
    assert response.status_code == 404


def _store_suggestion(
    app: FastAPI,
    *,
    organization_id: str,
    lead_id: str,
    kind: str,
    content: dict[str, object],
) -> str:
    with app.state.session_factory() as db:
        suggestion = AISuggestion(
            organization_id=UUID(organization_id),
            lead_id=UUID(lead_id),
            kind=kind,
            status="ready",
            input_hash="hash",
            content=content,
        )
        db.add(suggestion)
        db.commit()
        return str(suggestion.id)


def test_list_apply_and_dismiss_stored_suggestions(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    lead = _lead(client, user.headers)
    categorization = _store_suggestion(
        app,
        organization_id=user.organization_id,
        lead_id=str(lead["id"]),
        kind="categorization",
        content={"course_interest": "NEET", "priority": "high"},
    )
    dismiss_me = _store_suggestion(
        app,
        organization_id=user.organization_id,
        lead_id=str(lead["id"]),
        kind="priority",
        content={"priority": "urgent"},
    )

    listed = client.get(
        f"{AI}/suggestions",
        headers=user.headers,
        params={"lead_id": lead["id"]},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 2

    applied = client.post(
        f"{AI}/suggestions/{categorization}/apply", headers=user.headers
    )
    assert applied.status_code == 200, applied.text
    body = applied.json()
    assert body["suggestion"]["status"] == "applied"
    assert body["lead"]["course_interest"] == "NEET"
    assert body["lead"]["priority"] == "high"

    duplicate = client.post(
        f"{AI}/suggestions/{categorization}/apply", headers=user.headers
    )
    assert duplicate.status_code == 409

    dismissed = client.post(
        f"{AI}/suggestions/{dismiss_me}/dismiss", headers=user.headers
    )
    assert dismissed.status_code == 204

    with app.state.session_factory() as db:
        activity = db.scalar(
            select(Activity).where(
                Activity.type == ActivityType.AI_SUGGESTION_APPLIED.value
            )
        )
        assert activity is not None
        assert activity.metadata_["suggestion_id"] == categorization


def test_summary_cannot_be_applied(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    lead = _lead(client, user.headers)
    suggestion = _store_suggestion(
        app,
        organization_id=user.organization_id,
        lead_id=str(lead["id"]),
        kind="summary",
        content={"summary": "A summary"},
    )

    response = client.post(
        f"{AI}/suggestions/{suggestion}/apply", headers=user.headers
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "automation_not_applicable"


def test_demo_reset_requires_demo_workspace(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    denied = client.post("/api/v1/demo/reset", headers=user.headers)
    assert denied.status_code == 403

    with app.state.session_factory() as db:
        organization = db.get(Organization, UUID(user.organization_id))
        assert organization is not None
        organization.is_demo = True
        db.commit()

    lead = _lead(client, user.headers)
    assert lead["id"]

    reset = client.post("/api/v1/demo/reset", headers=user.headers)
    assert reset.status_code == 200, reset.text
    body = reset.json()
    assert body["leads"] == 1
    assert body["activities"] >= 1
    assert body["reset_at"]

    with app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Lead)) == 0
        automations = db.scalar(select(func.count()).select_from(Automation))
        assert automations == 5
