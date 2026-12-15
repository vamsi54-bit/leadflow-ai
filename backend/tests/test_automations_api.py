"""Automation Center API: workflow config, run history and notification records."""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.automation.engine import process_tick

AUTOMATIONS = "/api/v1/automations"
RUNS = "/api/v1/automation-runs"
NOTIFICATIONS = "/api/v1/notifications"
LEADS = "/api/v1/leads"


def _create_lead(
    client: TestClient, headers: dict[str, str], index: int = 0
) -> dict[str, object]:
    response = client.post(
        LEADS,
        headers=headers,
        json={
            "name": f"Auto Lead {index}",
            "email": f"auto{index}@example.com",
            "course_interest": "NEET",
            "source": "website_form",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _automations(client: TestClient, headers: dict[str, str]) -> dict[str, dict]:
    response = client.get(AUTOMATIONS, headers=headers)
    assert response.status_code == 200, response.text
    return {item["key"]: item for item in response.json()}


def test_email_status_reports_recorded_only_by_default(
    client: TestClient, register_user
) -> None:
    user = register_user()

    unauthenticated = client.get(f"{AUTOMATIONS}/email-status")
    assert unauthenticated.status_code == 401

    response = client.get(f"{AUTOMATIONS}/email-status", headers=user.headers)

    assert response.status_code == 200, response.text
    assert response.json() == {"enabled": False, "provider": "recorded_only"}


def test_default_workflows_are_provisioned(client: TestClient, register_user) -> None:
    user = register_user()

    items = _automations(client, user.headers)

    assert set(items) == {
        "new_lead_acknowledgement",
        "owner_new_lead_alert",
        "follow_up_reminder",
        "inactive_lead_detection",
        "status_change_notification",
    }
    assert items["new_lead_acknowledgement"]["is_enabled"] is True
    assert items["owner_new_lead_alert"]["is_enabled"] is True
    assert items["follow_up_reminder"]["is_enabled"] is False
    assert items["inactive_lead_detection"]["is_enabled"] is False
    assert items["status_change_notification"]["is_enabled"] is False

    detail = client.get(
        f"{AUTOMATIONS}/{items['new_lead_acknowledgement']['id']}",
        headers=user.headers,
    )
    assert detail.status_code == 200
    assert detail.json()["key"] == "new_lead_acknowledgement"
    assert detail.json()["trigger"] == "lead_created"
    assert detail.json()["action_type"] == "send_email"
    assert detail.json()["last_run"] is None


def test_enable_disable_and_partial_config_update(
    client: TestClient, register_user
) -> None:
    user = register_user()
    reminder = _automations(client, user.headers)["follow_up_reminder"]

    enabled = client.patch(
        f"{AUTOMATIONS}/{reminder['id']}",
        headers=user.headers,
        json={"is_enabled": True},
    )
    assert enabled.status_code == 200
    assert enabled.json()["is_enabled"] is True

    disabled = client.patch(
        f"{AUTOMATIONS}/{reminder['id']}",
        headers=user.headers,
        json={"is_enabled": False},
    )
    assert disabled.status_code == 200
    assert disabled.json()["is_enabled"] is False

    original_body = enabled.json()["config"]["body_template"]
    changed = client.patch(
        f"{AUTOMATIONS}/{reminder['id']}",
        headers=user.headers,
        json={"config": {"subject_template": "Reminder: {{lead_name}}"}},
    )
    assert changed.status_code == 200
    config = changed.json()["config"]
    assert config["subject_template"] == "Reminder: {{lead_name}}"
    assert config["body_template"] == original_body
    assert config["max_reminders"] == 2


@pytest.mark.parametrize(
    "config",
    [
        {"body_template": "Hello {{unknown_variable}}"},
        {"body_template": "Hello", "bogus": 1},
        {"subject_template": "   "},
        {"subject_template": "Hi {{ lead_name "},
        {"max_reminders": 0},
        {"max_reminders": 11},
        {"max_reminders": "two"},
    ],
)
def test_invalid_reminder_config_is_rejected(
    client: TestClient, register_user, config: dict[str, object]
) -> None:
    user = register_user()
    reminder = _automations(client, user.headers)["follow_up_reminder"]

    response = client.patch(
        f"{AUTOMATIONS}/{reminder['id']}",
        headers=user.headers,
        json={"config": config},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_inactive_lead_config_validation(
    client: TestClient, register_user
) -> None:
    user = register_user()
    inactive = _automations(client, user.headers)["inactive_lead_detection"]

    valid = client.patch(
        f"{AUTOMATIONS}/{inactive['id']}",
        headers=user.headers,
        json={
            "config": {
                "inactive_after_days": 14,
                "due_in_days": 2,
                "notes_template": "Reach {{lead_name}}",
            }
        },
    )
    assert valid.status_code == 200
    assert valid.json()["config"]["inactive_after_days"] == 14

    too_soon = client.patch(
        f"{AUTOMATIONS}/{inactive['id']}",
        headers=user.headers,
        json={"config": {"inactive_after_days": 0}},
    )
    too_far = client.patch(
        f"{AUTOMATIONS}/{inactive['id']}",
        headers=user.headers,
        json={"config": {"due_in_days": 31}},
    )
    unknown = client.patch(
        f"{AUTOMATIONS}/{inactive['id']}",
        headers=user.headers,
        json={"config": {"extra": "nope"}},
    )

    assert too_soon.status_code == 422
    assert too_far.status_code == 422
    assert unknown.status_code == 422


def test_status_change_config_validation(
    client: TestClient, register_user
) -> None:
    user = register_user()
    status = _automations(client, user.headers)["status_change_notification"]

    valid = client.patch(
        f"{AUTOMATIONS}/{status['id']}",
        headers=user.headers,
        json={"config": {"notify_on": ["converted", "lost", "converted"]}},
    )
    assert valid.status_code == 200
    assert valid.json()["config"]["notify_on"] == ["converted", "lost"]

    empty = client.patch(
        f"{AUTOMATIONS}/{status['id']}",
        headers=user.headers,
        json={"config": {"notify_on": []}},
    )
    unknown = client.patch(
        f"{AUTOMATIONS}/{status['id']}",
        headers=user.headers,
        json={"config": {"notify_on": ["bogus"]}},
    )

    assert empty.status_code == 422
    assert unknown.status_code == 422


def test_run_history_filters_sort_and_pagination(
    client: TestClient, register_user
) -> None:
    user = register_user()
    leads = [_create_lead(client, user.headers, index) for index in range(3)]

    response = client.get(RUNS, headers=user.headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 6  # two enabled workflows per lead
    assert all(item["status"] == "queued" for item in body["items"])

    by_automation = client.get(
        f"{RUNS}?automation_id={body['items'][0]['automation_id']}",
        headers=user.headers,
    )
    assert by_automation.json()["total"] == 3

    by_lead = client.get(
        f"{RUNS}?lead_id={leads[0]['id']}", headers=user.headers
    )
    assert by_lead.json()["total"] == 2

    queued = client.get(f"{RUNS}?status=queued", headers=user.headers)
    succeeded = client.get(f"{RUNS}?status=succeeded", headers=user.headers)
    combined = client.get(
        f"{RUNS}?status=queued,failed", headers=user.headers
    )
    assert queued.json()["total"] == 6
    assert succeeded.json()["total"] == 0
    assert combined.json()["total"] == 6

    paged = client.get(f"{RUNS}?page=2&page_size=4", headers=user.headers)
    assert paged.json()["total"] == 6
    assert paged.json()["total_pages"] == 2
    assert len(paged.json()["items"]) == 2

    ascending = client.get(f"{RUNS}?sort=created_at:asc", headers=user.headers)
    assert [
        item["created_at"] for item in ascending.json()["items"]
    ] == sorted(item["created_at"] for item in ascending.json()["items"])

    nested = client.get(
        f"{AUTOMATIONS}/{body['items'][0]['automation_id']}/runs",
        headers=user.headers,
    )
    assert nested.status_code == 200
    assert nested.json()["total"] == 3

    for query in ("status=bogus", "sort=email:asc"):
        rejected = client.get(f"{RUNS}?{query}", headers=user.headers)
        assert rejected.status_code == 422
        assert rejected.json()["error"]["code"] == "unsupported_filter"


def test_notification_records_are_logged_only(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    leads = [_create_lead(client, user.headers, index) for index in range(3)]

    summary = process_tick(app.state.session_factory, app.state.settings)
    assert summary.execution.succeeded == 6
    assert summary.execution.failed == 0

    response = client.get(NOTIFICATIONS, headers=user.headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 6
    assert all(item["channel"] == "email" for item in body["items"])
    assert all(item["status"] == "logged" for item in body["items"])
    assert all(item["provider"] == "recorded_only" for item in body["items"])
    assert all(item["sent_at"] is None for item in body["items"])

    recipients = {item["recipient"] for item in body["items"]}
    assert "auto0@example.com" in recipients
    assert user.email in recipients

    logged = client.get(f"{NOTIFICATIONS}?status=logged", headers=user.headers)
    sent = client.get(f"{NOTIFICATIONS}?status=sent", headers=user.headers)
    by_lead = client.get(
        f"{NOTIFICATIONS}?lead_id={leads[0]['id']}", headers=user.headers
    )
    assert logged.json()["total"] == 6
    assert sent.json()["total"] == 0
    assert by_lead.json()["total"] == 2

    bad = client.get(f"{NOTIFICATIONS}?status=bogus", headers=user.headers)
    assert bad.status_code == 422


def test_runs_are_idempotent_across_ticks(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    _create_lead(client, user.headers)

    process_tick(app.state.session_factory, app.state.settings)
    process_tick(app.state.session_factory, app.state.settings)

    runs = client.get(RUNS, headers=user.headers).json()
    notifications = client.get(NOTIFICATIONS, headers=user.headers).json()
    assert runs["total"] == 2
    assert notifications["total"] == 2
    assert all(item["status"] == "succeeded" for item in runs["items"])


def test_automation_reads_are_workspace_scoped(
    client: TestClient, register_user
) -> None:
    owner = register_user(
        name="Owner One", email="owner1@example.com", organization_name="Org One"
    )
    stranger = register_user(
        name="Owner Two", email="owner2@example.com", organization_name="Org Two"
    )
    automation = _automations(client, owner.headers)["follow_up_reminder"]

    detail = client.get(
        f"{AUTOMATIONS}/{automation['id']}", headers=stranger.headers
    )
    patch = client.patch(
        f"{AUTOMATIONS}/{automation['id']}",
        headers=stranger.headers,
        json={"is_enabled": True},
    )
    nested_runs = client.get(
        f"{AUTOMATIONS}/{automation['id']}/runs", headers=stranger.headers
    )

    assert detail.status_code == 404
    assert patch.status_code == 404
    assert nested_runs.status_code == 404

    foreign_runs = client.get(
        f"{RUNS}?automation_id={uuid4()}", headers=stranger.headers
    )
    assert foreign_runs.status_code == 200
    assert foreign_runs.json()["total"] == 0


def test_automations_require_authentication(client: TestClient) -> None:
    assert client.get(AUTOMATIONS).status_code == 401
    assert client.get(RUNS).status_code == 401
    assert client.get(NOTIFICATIONS).status_code == 401
