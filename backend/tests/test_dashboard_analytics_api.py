"""Dashboard and analytics aggregates derive from persisted rows."""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.models.activity import Activity
from app.models.enums import ActivityType, ActorType, FollowUpStatus, LeadStatus
from app.models.follow_up import FollowUp
from app.models.lead import Lead
from app.models.user import User

DASHBOARD = "/api/v1/dashboard"
ANALYTICS = "/api/v1/analytics"
TZ = ZoneInfo("Asia/Kolkata")
# Mid-morning in the institute's timezone: today's 12:00 follow-up is still
# upcoming while yesterday-evening's is overdue. Freezing it keeps the
# aggregates deterministic whenever the suite runs.
FROZEN_NOW = datetime(2026, 3, 10, 3, 30, tzinfo=UTC)


@pytest.fixture(autouse=True)
def frozen_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.services.dashboard.utcnow", lambda: FROZEN_NOW)
    monkeypatch.setattr("app.services.analytics.utcnow", lambda: FROZEN_NOW)


def _seed(app: FastAPI, organization_id: str) -> None:
    now = FROZEN_NOW
    today = now.astimezone(TZ).date()
    start_today = datetime.combine(today, time.min, tzinfo=TZ).astimezone(UTC)
    org_id = UUID(organization_id)
    with app.state.session_factory() as db:
        leads = [
            Lead(
                organization_id=org_id,
                name="New One",
                email="new1@example.com",
                source="website_form",
                status=LeadStatus.NEW.value,
                priority="medium",
                created_at=now,
            ),
            Lead(
                organization_id=org_id,
                name="New Two",
                email="new2@example.com",
                source="referral",
                status=LeadStatus.CONTACTED.value,
                priority="high",
                created_at=now,
            ),
            Lead(
                organization_id=org_id,
                name="Converted",
                email="converted@example.com",
                source="website_form",
                status=LeadStatus.CONVERTED.value,
                priority="medium",
                converted_at=now,
                created_at=now,
            ),
            Lead(
                organization_id=org_id,
                name="Archived",
                email="archived@example.com",
                source="event",
                status=LeadStatus.ARCHIVED.value,
                priority="low",
                created_at=now,
            ),
        ]
        db.add_all(leads)
        db.flush()

        db.add_all(
            [
                FollowUp(
                    organization_id=org_id,
                    lead_id=leads[0].id,
                    due_at=start_today - timedelta(hours=1),
                    status=FollowUpStatus.PENDING.value,
                ),
                FollowUp(
                    organization_id=org_id,
                    lead_id=leads[1].id,
                    due_at=start_today + timedelta(hours=1),
                    status=FollowUpStatus.PENDING.value,
                ),
                FollowUp(
                    organization_id=org_id,
                    lead_id=leads[2].id,
                    due_at=start_today + timedelta(hours=12),
                    status=FollowUpStatus.PENDING.value,
                ),
                FollowUp(
                    organization_id=org_id,
                    lead_id=leads[2].id,
                    due_at=start_today + timedelta(hours=9),
                    status=FollowUpStatus.COMPLETED.value,
                    completed_at=start_today + timedelta(hours=10),
                ),
                FollowUp(
                    organization_id=org_id,
                    lead_id=leads[3].id,
                    due_at=start_today + timedelta(hours=8),
                    status=FollowUpStatus.CANCELLED.value,
                ),
            ]
        )
        db.add(
            Activity(
                organization_id=org_id,
                lead_id=leads[0].id,
                actor_type=ActorType.USER.value,
                actor_label="Tester",
                type=ActivityType.LEAD_CREATED.value,
                summary="Lead created.",
                created_at=now,
            )
        )
        db.commit()


def _register(client: TestClient, register_user) -> object:
    return register_user(email="aggregates@example.com")


def test_dashboard_summary_trends_sources_and_lists(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = _register(client, register_user)
    _seed(app, user.organization_id)

    summary = client.get(
        f"{DASHBOARD}/summary", headers=user.headers, params={"days": 7}
    )
    assert summary.status_code == 200, summary.text
    body = summary.json()
    assert body["total_leads"] == 3
    assert body["converted_leads"] == 1
    assert body["conversion_rate"] == 33.3
    assert body["follow_ups_due"] == 3
    assert body["follow_ups_overdue"] == 1
    assert body["period"]["days"] == 7
    assert body["period"]["timezone"] == "Asia/Kolkata"

    trends = client.get(
        f"{DASHBOARD}/trends", headers=user.headers, params={"days": 7}
    )
    assert trends.status_code == 200
    points = trends.json()["points"]
    assert len(points) == 7
    assert sum(point["created"] for point in points) == 4
    assert sum(point["converted"] for point in points) == 1

    sources = client.get(
        f"{DASHBOARD}/sources", headers=user.headers, params={"days": 7}
    )
    assert sources.status_code == 200
    items = sources.json()["items"]
    by_source = {item["source"]: item for item in items}
    assert by_source["website_form"]["count"] == 2
    assert by_source["website_form"]["percent"] == 50.0

    upcoming = client.get(
        f"{DASHBOARD}/upcoming-follow-ups",
        headers=user.headers,
        params={"limit": 10},
    )
    assert upcoming.status_code == 200
    upcoming_body = upcoming.json()
    assert len(upcoming_body) == 3
    assert upcoming_body[0]["due_at"] <= upcoming_body[1]["due_at"]

    recent = client.get(
        f"{DASHBOARD}/recent-activity", headers=user.headers, params={"limit": 10}
    )
    assert recent.status_code == 200
    assert len(recent.json()) == 1


def test_analytics_metrics_are_derived(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = _register(client, register_user)
    _seed(app, user.organization_id)
    today = FROZEN_NOW.astimezone(TZ).date().isoformat()

    overview = client.get(
        f"{ANALYTICS}/overview",
        headers=user.headers,
        params={"from": today, "to": today},
    )
    assert overview.status_code == 200, overview.text
    body = overview.json()
    assert body["total_leads"] == 3
    assert body["enquiries_in_period"] == 4
    assert body["converted_in_period"] == 1
    assert body["conversion_rate_all_time"] == 33.3
    assert body["cohort_conversion_rate"] == 25.0
    assert body["follow_up_completion_rate"] == 33.3

    timeseries = client.get(
        f"{ANALYTICS}/timeseries",
        headers=user.headers,
        params={"from": today, "to": today, "interval": "day"},
    )
    assert timeseries.status_code == 200
    assert timeseries.json()["points"] == [
        {"bucket_start": today, "created": 4, "converted": 1}
    ]

    statuses = client.get(
        f"{ANALYTICS}/breakdown",
        headers=user.headers,
        params={"from": today, "to": today, "dimension": "status"},
    )
    assert statuses.status_code == 200
    status_items = {item["key"]: item["count"] for item in statuses.json()["items"]}
    assert status_items == {
        "new": 1,
        "contacted": 1,
        "converted": 1,
        "archived": 1,
    }

    courses = client.get(
        f"{ANALYTICS}/breakdown",
        headers=user.headers,
        params={"from": today, "to": today, "dimension": "course"},
    )
    assert courses.status_code == 200
    assert courses.json()["items"][0]["label"] == "Unspecified"

    follow_ups = client.get(
        f"{ANALYTICS}/follow-ups",
        headers=user.headers,
        params={"from": today, "to": today},
    )
    assert follow_ups.status_code == 200
    follow_body = follow_ups.json()
    assert follow_body["completed"] == 1
    assert follow_body["cancelled"] == 1
    assert follow_body["overdue_open"] + follow_body["pending_open"] == 2
    assert follow_body["overdue_open"] == 1
    assert follow_body["pending_open"] == 1
    assert follow_body["completion_rate"] == 33.3


def test_analytics_rejects_inverted_range(
    client: TestClient, register_user
) -> None:
    user = _register(client, register_user)
    response = client.get(
        f"{ANALYTICS}/overview",
        headers=user.headers,
        params={"from": "2026-12-10", "to": "2026-12-01"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "bad_request"


def test_meta_owners_lists_active_members(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = _register(client, register_user)
    with app.state.session_factory() as db:
        db.add(
            User(
                organization_id=UUID(user.organization_id),
                name="Inactive Member",
                email="inactive@example.com",
                password_hash=hash_password("supersecret1"),
                role="owner",
                is_active=False,
            )
        )
        db.commit()

    response = client.get("/api/v1/meta/owners", headers=user.headers)
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["id"] == user.id
    assert body[0]["role"] == "owner"



def test_activity_trail_and_archived_default(
    client: TestClient, register_user
) -> None:
    user = _register(client, register_user)
    created = client.post(
        "/api/v1/leads",
        headers=user.headers,
        json={"name": "Archived Lead", "email": "arch@example.com"},
    )
    assert created.status_code == 201
    lead_id = created.json()["id"]
    archived = client.patch(
        f"/api/v1/leads/{lead_id}",
        headers=user.headers,
        json={"status": "archived"},
    )
    assert archived.status_code == 200

    listed = client.get("/api/v1/leads", headers=user.headers)
    assert listed.status_code == 200
    # The backend includes archived rows unless a status filter excludes them.
    assert listed.json()["total"] == 1
