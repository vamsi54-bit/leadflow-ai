"""Lead management API: CRUD, search, filters, bulk actions and isolation."""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import hash_password
from app.database.types import utcnow
from app.models.activity import Activity
from app.models.automation import AutomationRun
from app.models.follow_up import FollowUp
from app.models.lead import Lead
from app.models.user import User

LEADS = "/api/v1/leads"


def _lead_payload(index: int = 0, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": f"Lead {index}",
        "email": f"lead{index}@example.com",
        "phone": None,
        "course_interest": "JEE",
        "source": "phone",
        "priority": "medium",
    }
    payload.update(overrides)
    return payload


def _create(
    client: TestClient,
    headers: dict[str, str],
    index: int = 0,
    **overrides: object,
) -> dict[str, object]:
    response = client.post(
        LEADS, headers=headers, json=_lead_payload(index, **overrides)
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_create_lead_defaults_and_side_effects(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()

    response = client.post(
        LEADS,
        headers=user.headers,
        json={
            "name": "  Riya Sharma  ",
            "email": " Riya@Example.com ",
            "phone": "+91 98765-43210",
            "course_interest": "JEE Advanced",
            "message": "  Weekend batches?  ",
            "priority": "high",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Riya Sharma"
    assert body["email"] == "riya@example.com"
    assert body["phone"] == "+919876543210"
    assert body["source"] == "phone"
    assert body["status"] == "new"
    assert body["owner_id"] == user.id
    assert body["owner_name"] == user.name
    assert body["enquiry_count"] == 1
    assert body["next_follow_up_at"] is None

    with app.state.session_factory() as db:
        lead = db.get(Lead, UUID(body["id"]))
        assert lead is not None
        activities = db.scalars(
            select(Activity).where(Activity.lead_id == lead.id)
        ).all()
        assert [item.type for item in activities] == ["lead_created"]
        runs = db.scalars(
            select(AutomationRun).where(AutomationRun.lead_id == lead.id)
        ).all()
        assert len(runs) == 2
        assert all(item.status == "queued" for item in runs)


def test_create_lead_requires_authentication(client: TestClient) -> None:
    response = client.post(LEADS, json=_lead_payload())

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_create_lead_requires_a_contact_detail(
    client: TestClient, register_user
) -> None:
    user = register_user()

    response = client.post(
        LEADS,
        headers=user.headers,
        json={"name": "No contact", "email": None, "phone": None},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_duplicate_detection_and_override(
    client: TestClient, register_user
) -> None:
    user = register_user()
    first = _create(client, user.headers, 0)

    duplicate = client.post(LEADS, headers=user.headers, json=_lead_payload(0))
    overridden = client.post(
        f"{LEADS}?allow_duplicate=true",
        headers=user.headers,
        json=_lead_payload(0, name="Second enquiry"),
    )

    assert duplicate.status_code == 409
    error = duplicate.json()["error"]
    assert error["code"] == "conflict"
    assert error["details"][0]["existing_lead_id"] == first["id"]
    assert overridden.status_code == 201
    assert overridden.json()["id"] != first["id"]


def test_list_search_filter_sort_and_pagination(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    _create(client, user.headers, 0, name="Aarav", course_interest="JEE")
    _create(client, user.headers, 1, name="Bhavna", course_interest="NEET")
    _create(
        client,
        user.headers,
        2,
        name="Chirag",
        course_interest="IELTS",
        priority="urgent",
        source="referral",
    )

    search = client.get(f"{LEADS}?q=nee", headers=user.headers)
    filtered = client.get(
        f"{LEADS}?status=new&priority=urgent&source=referral",
        headers=user.headers,
    )
    sorted_by_name = client.get(f"{LEADS}?sort=name:asc", headers=user.headers)
    sorted_by_priority = client.get(
        f"{LEADS}?sort=priority:desc", headers=user.headers
    )
    paged = client.get(f"{LEADS}?page=2&page_size=2", headers=user.headers)

    assert search.status_code == 200
    assert [item["name"] for item in search.json()["items"]] == ["Bhavna"]
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["name"] == "Chirag"
    assert [item["name"] for item in sorted_by_name.json()["items"]] == [
        "Aarav",
        "Bhavna",
        "Chirag",
    ]
    assert sorted_by_priority.json()["items"][0]["name"] == "Chirag"
    assert paged.json()["page"] == 2
    assert paged.json()["page_size"] == 2
    assert paged.json()["total"] == 3
    assert paged.json()["total_pages"] == 2
    assert len(paged.json()["items"]) == 1

    # The leads were created in this test, so today's org-timezone range matches.
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
    dated = client.get(
        f"{LEADS}?created_from={today}&created_to={today}",
        headers=user.headers,
    )
    assert dated.status_code == 200
    assert dated.json()["total"] == 3

    with app.state.session_factory() as db:
        lead = db.scalar(select(Lead).where(Lead.email == "lead0@example.com"))
        db.add(
            FollowUp(
                organization_id=UUID(user.organization_id),
                lead_id=lead.id,
                due_at=utcnow() + timedelta(days=1),
                status="pending",
                created_by=UUID(user.id),
            )
        )
        db.commit()

    with_follow_up = client.get(f"{LEADS}?has_follow_up=true", headers=user.headers)
    without_follow_up = client.get(
        f"{LEADS}?has_follow_up=false", headers=user.headers
    )
    assert with_follow_up.json()["total"] == 1
    assert without_follow_up.json()["total"] == 2


def test_unsupported_filters_are_rejected(
    client: TestClient, register_user
) -> None:
    user = register_user()

    bad_status = client.get(f"{LEADS}?status=unknown", headers=user.headers)
    bad_sort = client.get(f"{LEADS}?sort=email:asc", headers=user.headers)

    assert bad_status.status_code == 422
    assert bad_status.json()["error"]["code"] == "unsupported_filter"
    assert bad_sort.status_code == 422
    assert bad_sort.json()["error"]["code"] == "unsupported_filter"


def test_lead_detail_includes_counts_and_recent_activity(
    client: TestClient, register_user
) -> None:
    user = register_user()
    lead = _create(client, user.headers, 0)
    client.post(
        f"{LEADS}/{lead['id']}/notes",
        headers=user.headers,
        json={"body": "Called about fees."},
    )

    response = client.get(f"{LEADS}/{lead['id']}", headers=user.headers)

    assert response.status_code == 200
    body = response.json()
    assert body["counts"]["notes"] == 1
    assert body["counts"]["follow_ups_pending"] == 0
    assert body["counts"]["follow_ups_completed"] == 0
    assert body["counts"]["ai_suggestions"] == 0
    assert [item["type"] for item in body["recent_activity"]][0] == "note_added"


def test_update_lead_fields_status_machine_and_activities(
    client: TestClient, register_user
) -> None:
    user = register_user()
    lead = _create(client, user.headers, 0)

    contacted = client.patch(
        f"{LEADS}/{lead['id']}",
        headers=user.headers,
        json={"status": "contacted", "priority": "high", "name": "Riya S."},
    )
    assert contacted.status_code == 200
    assert contacted.json()["status"] == "contacted"
    assert contacted.json()["priority"] == "high"
    assert contacted.json()["last_contacted_at"] is not None
    assert contacted.json()["converted_at"] is None

    qualified = client.patch(
        f"{LEADS}/{lead['id']}", headers=user.headers, json={"status": "qualified"}
    )
    converted = client.patch(
        f"{LEADS}/{lead['id']}", headers=user.headers, json={"status": "converted"}
    )
    assert qualified.status_code == 200
    assert converted.status_code == 200
    assert converted.json()["converted_at"] is not None

    reopened = client.patch(
        f"{LEADS}/{lead['id']}", headers=user.headers, json={"status": "contacted"}
    )
    assert reopened.status_code == 200
    assert reopened.json()["converted_at"] is None

    unassigned = client.patch(
        f"{LEADS}/{lead['id']}", headers=user.headers, json={"owner_id": None}
    )
    assert unassigned.status_code == 200
    assert unassigned.json()["owner_id"] is None
    assert unassigned.json()["owner_name"] is None

    with_follow_up = client.get(
        f"{LEADS}/{lead['id']}/activity?type=status_changed&page_size=100",
        headers=user.headers,
    )
    types = [
        item["type"] for item in with_follow_up.json()["items"]
    ]
    assert types == ["status_changed"] * 4


def test_illegal_status_transition_is_rejected(
    client: TestClient, register_user
) -> None:
    user = register_user()
    lead = _create(client, user.headers, 0)

    response = client.patch(
        f"{LEADS}/{lead['id']}", headers=user.headers, json={"status": "converted"}
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_transition"


def test_update_cannot_remove_the_last_contact_detail(
    client: TestClient, register_user
) -> None:
    user = register_user()
    lead = _create(client, user.headers, 0)

    response = client.patch(
        f"{LEADS}/{lead['id']}",
        headers=user.headers,
        json={"email": None, "phone": None},
    )

    assert response.status_code == 422


def test_delete_is_a_soft_delete(
    client: TestClient, register_user
) -> None:
    user = register_user()
    lead = _create(client, user.headers, 0)

    deleted = client.delete(f"{LEADS}/{lead['id']}", headers=user.headers)
    read = client.get(f"{LEADS}/{lead['id']}", headers=user.headers)
    listed = client.get(LEADS, headers=user.headers)

    assert deleted.status_code == 204
    assert read.status_code == 404
    assert listed.json()["total"] == 0


def test_bulk_actions_report_partial_success(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    with app.state.session_factory() as db:
        coworker = User(
            organization_id=UUID(user.organization_id),
            name="Ravi Kumar",
            email="ravi@example.com",
            password_hash=hash_password("supersecret1"),
            role="owner",
            is_active=True,
        )
        db.add(coworker)
        db.commit()
        coworker_id = str(coworker.id)

    first = _create(client, user.headers, 0)
    second = _create(client, user.headers, 1)
    third = _create(client, user.headers, 2)

    priority = client.post(
        f"{LEADS}/bulk",
        headers=user.headers,
        json={"ids": [first["id"], second["id"]], "action": "set_priority", "value": "high"},
    )
    archive = client.post(
        f"{LEADS}/bulk",
        headers=user.headers,
        json={"ids": [first["id"], second["id"]], "action": "archive"},
    )
    restore = client.post(
        f"{LEADS}/bulk",
        headers=user.headers,
        json={"ids": [first["id"], second["id"]], "action": "restore"},
    )
    partial = client.post(
        f"{LEADS}/bulk",
        headers=user.headers,
        json={
            "ids": [third["id"], str(uuid4())],
            "action": "set_status",
            "value": "contacted",
        },
    )
    assign = client.post(
        f"{LEADS}/bulk",
        headers=user.headers,
        json={"ids": [third["id"]], "action": "assign", "value": coworker_id},
    )

    assert priority.status_code == 200
    assert priority.json()["updated"] == 2
    assert archive.json()["updated"] == 2
    assert restore.json()["updated"] == 2
    assert partial.json()["updated"] == 1
    assert partial.json()["skipped"][0]["reason"] == "not_found"
    assert assign.json()["updated"] == 1

    assigned = client.get(f"{LEADS}/{third['id']}", headers=user.headers)
    assert assigned.json()["owner_id"] == coworker_id
    assert assigned.json()["owner_name"] == "Ravi Kumar"

    archived = client.get(f"{LEADS}?status=archived", headers=user.headers)
    assert archived.json()["total"] == 0


def test_bulk_invalid_transition_is_skipped(
    client: TestClient, register_user
) -> None:
    user = register_user()
    lead = _create(client, user.headers, 0)

    response = client.post(
        f"{LEADS}/bulk",
        headers=user.headers,
        json={"ids": [lead["id"]], "action": "set_status", "value": "converted"},
    )

    assert response.status_code == 200
    assert response.json()["updated"] == 0
    assert response.json()["skipped"][0]["reason"] == "invalid_transition"


def test_cross_workspace_access_is_reported_as_not_found(
    client: TestClient, register_user
) -> None:
    owner = register_user()
    stranger = register_user(
        name="Bob",
        email="bob@example.com",
        organization_name="Second Academy",
    )
    lead = _create(client, owner.headers, 0)
    note = client.post(
        f"{LEADS}/{lead['id']}/notes",
        headers=owner.headers,
        json={"body": "Private note."},
    ).json()

    read = client.get(f"{LEADS}/{lead['id']}", headers=stranger.headers)
    update = client.patch(
        f"{LEADS}/{lead['id']}",
        headers=stranger.headers,
        json={"name": "Hijacked"},
    )
    delete = client.delete(f"{LEADS}/{lead['id']}", headers=stranger.headers)
    notes = client.get(
        f"{LEADS}/{lead['id']}/notes", headers=stranger.headers
    )
    activity = client.get(
        f"{LEADS}/{lead['id']}/activity", headers=stranger.headers
    )
    note_read = client.patch(
        f"/api/v1/notes/{note['id']}",
        headers=stranger.headers,
        json={"body": "Hijacked note."},
    )
    outsider_list = client.get(LEADS, headers=stranger.headers)
    outsider_bulk = client.post(
        f"{LEADS}/bulk",
        headers=stranger.headers,
        json={"ids": [lead["id"]], "action": "set_priority", "value": "high"},
    )

    for response in (read, update, delete, notes, activity):
        assert response.status_code == 404
    assert note_read.status_code == 404
    assert outsider_list.json()["total"] == 0
    assert outsider_bulk.json()["updated"] == 0
    assert outsider_bulk.json()["skipped"][0]["reason"] == "not_found"


def test_owner_must_belong_to_the_workspace(
    client: TestClient, register_user
) -> None:
    owner = register_user()
    stranger = register_user(
        name="Bob",
        email="bob@example.com",
        organization_name="Second Academy",
    )

    response = client.post(
        LEADS,
        headers=owner.headers,
        json=_lead_payload(0, owner_id=stranger.id),
    )

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "owner_id"


def test_client_cannot_supply_an_organization_id(
    client: TestClient, register_user
) -> None:
    user = register_user()

    response = client.post(
        LEADS,
        headers=user.headers,
        json=_lead_payload(0, organization_id=str(uuid4())),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_lead_notes_crud_and_activity(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    lead = _create(client, user.headers, 0)

    created = client.post(
        f"{LEADS}/{lead['id']}/notes",
        headers=user.headers,
        json={"body": "  Called, asked for fee details.  "},
    )
    assert created.status_code == 201
    note = created.json()
    assert note["body"] == "Called, asked for fee details."
    assert note["author_name"] == user.name

    listed = client.get(f"{LEADS}/{lead['id']}/notes", headers=user.headers)
    assert listed.json()["total"] == 1

    updated = client.patch(
        f"/api/v1/notes/{note['id']}",
        headers=user.headers,
        json={"body": "Called again."},
    )
    nested_update = client.patch(
        f"{LEADS}/{lead['id']}/notes/{note['id']}",
        headers=user.headers,
        json={"body": "Called once more."},
    )
    assert updated.status_code == 200
    assert updated.json()["body"] == "Called again."
    assert nested_update.status_code == 200
    assert nested_update.json()["body"] == "Called once more."

    deleted = client.delete(
        f"{LEADS}/{lead['id']}/notes/{note['id']}", headers=user.headers
    )
    assert deleted.status_code == 204
    assert client.get(f"{LEADS}/{lead['id']}/notes", headers=user.headers).json()[
        "total"
    ] == 0

    with app.state.session_factory() as db:
        types = [
            item.type
            for item in db.scalars(
                select(Activity)
                .where(Activity.lead_id == UUID(lead["id"]))
                .order_by(Activity.created_at)
            ).all()
        ]
    assert types == ["lead_created", "note_added", "note_updated", "note_updated", "note_deleted"]


def test_activity_filter_and_pagination(
    client: TestClient, register_user
) -> None:
    user = register_user()
    lead = _create(client, user.headers, 0)
    client.post(
        f"{LEADS}/{lead['id']}/notes",
        headers=user.headers,
        json={"body": "First note."},
    )

    all_items = client.get(
        f"{LEADS}/{lead['id']}/activity", headers=user.headers
    )
    notes_only = client.get(
        f"{LEADS}/{lead['id']}/activity?type=note_added", headers=user.headers
    )
    paged = client.get(
        f"{LEADS}/{lead['id']}/activity?page=1&page_size=1", headers=user.headers
    )
    unknown = client.get(
        f"{LEADS}/{lead['id']}/activity?type=not_real", headers=user.headers
    )

    assert all_items.json()["total"] == 2
    assert notes_only.json()["total"] == 1
    assert notes_only.json()["items"][0]["type"] == "note_added"
    assert paged.json()["total_pages"] == 2
    assert unknown.status_code == 422
    assert unknown.json()["error"]["code"] == "unsupported_filter"
