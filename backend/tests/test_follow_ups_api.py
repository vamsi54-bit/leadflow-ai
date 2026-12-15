"""Follow-up lifecycle API: creation, buckets, transitions and isolation."""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database.types import utcnow
from app.models.automation import Automation, AutomationRun
from app.models.follow_up import FollowUp
from app.models.lead import Lead

FOLLOW_UPS = "/api/v1/follow-ups"
LEADS = "/api/v1/leads"


def _future(minutes: int = 30) -> str:
    return (utcnow() + timedelta(minutes=minutes)).isoformat()


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _create_lead(
    client: TestClient,
    headers: dict[str, str],
    index: int = 0,
    **overrides: object,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": f"Follow Lead {index}",
        "email": f"follow{index}@example.com",
        "course_interest": "JEE",
        "source": "phone",
    }
    payload.update(overrides)
    response = client.post(LEADS, headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _create_follow_up(
    client: TestClient,
    headers: dict[str, str],
    lead_id: str,
    *,
    due_at: str | None = None,
    assigned_to: object = ...,
    notes: str | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "lead_id": lead_id,
        "due_at": due_at or _future(),
        "notes": notes,
    }
    if assigned_to is not ...:
        payload["assigned_to"] = assigned_to
    response = client.post(FOLLOW_UPS, headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_defaults_assignee_and_records_activity(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    lead = _create_lead(client, user.headers)

    created = _create_follow_up(
        client, user.headers, str(lead["id"]), notes="  Call after 6pm  "
    )

    assert created["status"] == "pending"
    assert created["assigned_to"] == user.id
    assert created["assigned_to_name"] == user.name
    assert created["lead_id"] == lead["id"]
    assert created["lead_name"] == lead["name"]
    assert created["notes"] == "Call after 6pm"
    assert created["is_overdue"] is False
    assert created["completed_at"] is None

    with app.state.session_factory() as db:
        follow_up = db.get(FollowUp, UUID(str(created["id"])))
        assert follow_up is not None
        lead_row = db.get(Lead, UUID(str(lead["id"])))
        assert lead_row.last_activity_at is not None


def test_explicit_null_assignee_stays_unassigned(
    client: TestClient, register_user
) -> None:
    user = register_user()
    lead = _create_lead(client, user.headers)

    created = _create_follow_up(
        client, user.headers, str(lead["id"]), assigned_to=None
    )

    assert created["assigned_to"] is None
    assert created["assigned_to_name"] is None


def test_create_rejects_archived_lead(client: TestClient, register_user) -> None:
    user = register_user()
    lead = _create_lead(client, user.headers)
    archived = client.patch(
        f"{LEADS}/{lead['id']}",
        headers=user.headers,
        json={"status": "archived"},
    )
    assert archived.status_code == 200

    response = client.post(
        FOLLOW_UPS,
        headers=user.headers,
        json={"lead_id": lead["id"], "due_at": _future()},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_create_rejects_due_at_in_the_past(
    client: TestClient, register_user
) -> None:
    user = register_user()
    lead = _create_lead(client, user.headers)
    past = (utcnow() - timedelta(minutes=1)).isoformat()

    response = client.post(
        FOLLOW_UPS,
        headers=user.headers,
        json={"lead_id": lead["id"], "due_at": past},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_only_one_pending_follow_up_per_lead(
    client: TestClient, register_user
) -> None:
    user = register_user()
    lead = _create_lead(client, user.headers)
    _create_follow_up(client, user.headers, str(lead["id"]))

    duplicate = client.post(
        FOLLOW_UPS,
        headers=user.headers,
        json={"lead_id": lead["id"], "due_at": _future(60)},
    )

    assert duplicate.status_code == 409
    error = duplicate.json()["error"]
    assert error["code"] == "duplicate_pending_follow_up"


def test_full_lifecycle_complete_cancel_and_reopen(
    client: TestClient, register_user
) -> None:
    user = register_user()
    lead = _create_lead(client, user.headers)
    created = _create_follow_up(client, user.headers, str(lead["id"]))
    follow_up_id = created["id"]

    read = client.get(f"{FOLLOW_UPS}/{follow_up_id}", headers=user.headers)
    assert read.status_code == 200
    assert read.json()["id"] == follow_up_id

    new_due = _future(120)
    updated = client.patch(
        f"{FOLLOW_UPS}/{follow_up_id}",
        headers=user.headers,
        json={"due_at": new_due, "notes": "Now later", "assigned_to": None},
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["notes"] == "Now later"
    assert body["assigned_to"] is None
    assert _parse(body["due_at"]) == _parse(new_due)

    past = (utcnow() - timedelta(days=1)).isoformat()
    rejected = client.patch(
        f"{FOLLOW_UPS}/{follow_up_id}",
        headers=user.headers,
        json={"due_at": past},
    )
    assert rejected.status_code == 422

    completed = client.post(
        f"{FOLLOW_UPS}/{follow_up_id}/complete", headers=user.headers
    )
    assert completed.status_code == 204
    after_complete = client.get(
        f"{FOLLOW_UPS}/{follow_up_id}", headers=user.headers
    ).json()
    assert after_complete["status"] == "completed"
    assert after_complete["completed_at"] is not None
    assert after_complete["is_overdue"] is False

    repeat = client.post(
        f"{FOLLOW_UPS}/{follow_up_id}/complete", headers=user.headers
    )
    assert repeat.status_code == 409
    assert repeat.json()["error"]["code"] == "invalid_transition"

    reopened = client.post(
        f"{FOLLOW_UPS}/{follow_up_id}/reopen",
        headers=user.headers,
        json={"due_at": _future(180)},
    )
    assert reopened.status_code == 204
    assert (
        client.get(f"{FOLLOW_UPS}/{follow_up_id}", headers=user.headers).json()[
            "status"
        ]
        == "pending"
    )

    cancelled = client.post(
        f"{FOLLOW_UPS}/{follow_up_id}/cancel", headers=user.headers
    )
    assert cancelled.status_code == 204
    assert (
        client.get(f"{FOLLOW_UPS}/{follow_up_id}", headers=user.headers).json()[
            "status"
        ]
        == "cancelled"
    )

    cannot_reopen_cancelled = client.post(
        f"{FOLLOW_UPS}/{follow_up_id}/reopen", headers=user.headers
    )
    assert cannot_reopen_cancelled.status_code == 409

    # Closing a follow-up frees the lead for a new pending commitment.
    _create_follow_up(client, user.headers, str(lead["id"]))


def test_closing_a_follow_up_skips_pending_reminder_runs(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    organization_id = UUID(user.organization_id)

    def _reminder_for(lead_id: str, follow_up_id: str) -> UUID:
        with app.state.session_factory() as db:
            automation = db.scalar(
                select(Automation).where(
                    Automation.organization_id == organization_id,
                    Automation.key == "follow_up_reminder",
                )
            )
            assert automation is not None
            run = AutomationRun(
                organization_id=organization_id,
                automation_id=automation.id,
                lead_id=UUID(lead_id),
                follow_up_id=UUID(follow_up_id),
                trigger="follow_up_due",
                status="queued",
                idempotency_key=str(uuid4()),
            )
            db.add(run)
            db.commit()
            return run.id

    # Completion.
    lead_complete = _create_lead(client, user.headers, 0)
    first = _create_follow_up(client, user.headers, str(lead_complete["id"]))
    run_id = _reminder_for(str(lead_complete["id"]), str(first["id"]))
    assert (
        client.post(
            f"{FOLLOW_UPS}/{first['id']}/complete", headers=user.headers
        ).status_code
        == 204
    )
    with app.state.session_factory() as db:
        run = db.get(AutomationRun, run_id)
        assert run.status == "skipped"
        assert run.skip_reason == "completed"

    # Reschedule.
    lead_reschedule = _create_lead(client, user.headers, 1)
    second = _create_follow_up(client, user.headers, str(lead_reschedule["id"]))
    run_id = _reminder_for(str(lead_reschedule["id"]), str(second["id"]))
    assert (
        client.patch(
            f"{FOLLOW_UPS}/{second['id']}",
            headers=user.headers,
            json={"due_at": _future(240)},
        ).status_code
        == 200
    )
    with app.state.session_factory() as db:
        run = db.get(AutomationRun, run_id)
        assert run.status == "skipped"
        assert run.skip_reason == "rescheduled"

    # Cancellation.
    lead_cancel = _create_lead(client, user.headers, 2)
    third = _create_follow_up(client, user.headers, str(lead_cancel["id"]))
    run_id = _reminder_for(str(lead_cancel["id"]), str(third["id"]))
    assert (
        client.post(
            f"{FOLLOW_UPS}/{third['id']}/cancel", headers=user.headers
        ).status_code
        == 204
    )
    with app.state.session_factory() as db:
        run = db.get(AutomationRun, run_id)
        assert run.status == "skipped"
        assert run.skip_reason == "cancelled"


def test_list_buckets_filters_sort_and_pagination(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    leads = [_create_lead(client, user.headers, index) for index in range(4)]

    now = utcnow()
    zone = ZoneInfo("Asia/Kolkata")
    local_date = now.astimezone(zone).date()
    start_today = datetime.combine(local_date, time.min, tzinfo=zone).astimezone(UTC)
    start_tomorrow = start_today + timedelta(days=1)
    organization_id = UUID(user.organization_id)
    user_id = UUID(user.id)

    with app.state.session_factory() as db:
        db.add_all(
            [
                FollowUp(
                    organization_id=organization_id,
                    lead_id=UUID(str(leads[0]["id"])),
                    assigned_to=user_id,
                    due_at=start_today + timedelta(hours=12),
                    status="pending",
                    created_by=user_id,
                ),
                FollowUp(
                    organization_id=organization_id,
                    lead_id=UUID(str(leads[1]["id"])),
                    assigned_to=user_id,
                    due_at=start_today - timedelta(hours=2),
                    status="pending",
                    created_by=user_id,
                ),
                FollowUp(
                    organization_id=organization_id,
                    lead_id=UUID(str(leads[2]["id"])),
                    assigned_to=user_id,
                    due_at=start_tomorrow + timedelta(hours=12),
                    status="pending",
                    created_by=user_id,
                ),
                FollowUp(
                    organization_id=organization_id,
                    lead_id=UUID(str(leads[3]["id"])),
                    assigned_to=user_id,
                    due_at=start_today + timedelta(hours=1),
                    status="completed",
                    completed_at=now,
                    created_by=user_id,
                ),
            ]
        )
        db.commit()

    def _list(query: str) -> dict[str, object]:
        response = client.get(f"{FOLLOW_UPS}?{query}", headers=user.headers)
        assert response.status_code == 200, response.text
        return response.json()

    today = _list("scope=today")
    overdue = _list("scope=overdue")
    upcoming = _list("scope=upcoming")
    completed = _list("scope=completed")
    every = _list("scope=all")

    assert today["counts"] == {
        "today": 1,
        "overdue": 1,
        "upcoming": 1,
        "completed": 1,
    }
    assert [item["lead_id"] for item in today["items"]] == [leads[0]["id"]]
    assert [item["lead_id"] for item in overdue["items"]] == [leads[1]["id"]]
    assert overdue["items"][0]["is_overdue"] is True
    assert [item["lead_id"] for item in upcoming["items"]] == [leads[2]["id"]]
    assert completed["items"][0]["status"] == "completed"
    assert every["total"] == 4

    by_lead = _list(f"scope=all&lead_id={leads[0]['id']}")
    assert by_lead["total"] == 1
    by_assignee = _list(f"scope=all&assigned_to={user.id}")
    assert by_assignee["total"] == 4
    unassigned = _list(f"scope=all&assigned_to={uuid4()}")
    assert unassigned["total"] == 0

    descending = _list("scope=all&sort=due_at:desc")
    assert descending["items"][0]["lead_id"] == leads[2]["id"]

    paged = _list("scope=all&page=2&page_size=2")
    assert paged["total"] == 4
    assert paged["total_pages"] == 2
    assert len(paged["items"]) == 2

    rejected = client.get(f"{FOLLOW_UPS}?sort=email:asc", headers=user.headers)
    assert rejected.status_code == 422
    assert rejected.json()["error"]["code"] == "unsupported_filter"


def test_cross_workspace_follow_ups_are_not_found(
    client: TestClient, register_user
) -> None:
    owner = register_user(
        name="Owner One", email="owner1@example.com", organization_name="Org One"
    )
    stranger = register_user(
        name="Owner Two", email="owner2@example.com", organization_name="Org Two"
    )
    lead = _create_lead(client, owner.headers)
    follow_up = _create_follow_up(client, owner.headers, str(lead["id"]))

    cross_create = client.post(
        FOLLOW_UPS,
        headers=stranger.headers,
        json={"lead_id": lead["id"], "due_at": _future()},
    )
    cross_read = client.get(
        f"{FOLLOW_UPS}/{follow_up['id']}", headers=stranger.headers
    )
    cross_complete = client.post(
        f"{FOLLOW_UPS}/{follow_up['id']}/complete", headers=stranger.headers
    )

    assert cross_create.status_code == 404
    assert cross_read.status_code == 404
    assert cross_complete.status_code == 404


def test_assignee_must_belong_to_the_workspace(
    client: TestClient, register_user
) -> None:
    owner = register_user(
        name="Owner One", email="owner1@example.com", organization_name="Org One"
    )
    stranger = register_user(
        name="Owner Two", email="owner2@example.com", organization_name="Org Two"
    )
    lead = _create_lead(client, owner.headers)

    response = client.post(
        FOLLOW_UPS,
        headers=owner.headers,
        json={
            "lead_id": lead["id"],
            "due_at": _future(),
            "assigned_to": stranger.id,
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_follow_ups_require_authentication(client: TestClient) -> None:
    assert client.get(FOLLOW_UPS).status_code == 401
    assert client.post(FOLLOW_UPS, json={}).status_code == 401
