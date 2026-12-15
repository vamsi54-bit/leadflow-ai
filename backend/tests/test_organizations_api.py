"""Organization profile API and tenancy authorization."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

ORG = "/api/v1/organizations/me"


def test_read_organization_returns_public_form_link(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()

    response = client.get(ORG, headers=user.headers)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == user.organization_id
    assert body["name"] == "Verma Academy"
    assert body["timezone"] == "Asia/Kolkata"
    assert body["public_form_key"]
    assert body["public_form_url"].endswith(f"/enquiry/{body['public_form_key']}")
    assert body["public_form_url"].startswith("http")
    assert body["is_demo"] is False
    assert "created_at" in body and "updated_at" in body


def test_update_organization_profile(client: TestClient, register_user) -> None:
    user = register_user()

    response = client.patch(
        ORG,
        headers=user.headers,
        json={
            "name": "Verma Academy of Excellence",
            "display_name": "Verma Academy",
            "timezone": "Asia/Dubai",
            "notify_email": "Owner@Example.com",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Verma Academy of Excellence"
    assert body["display_name"] == "Verma Academy"
    assert body["timezone"] == "Asia/Dubai"
    assert body["notify_email"] == "owner@example.com"

    reread = client.get(ORG, headers=user.headers).json()
    assert reread == body


def test_update_organization_rejects_bad_values(
    client: TestClient, register_user
) -> None:
    user = register_user()

    bad_timezone = client.patch(
        ORG, headers=user.headers, json={"timezone": "Mars/Olympus"}
    )
    null_timezone = client.patch(
        ORG, headers=user.headers, json={"timezone": None}
    )
    null_name = client.patch(ORG, headers=user.headers, json={"name": None})
    blank_name = client.patch(ORG, headers=user.headers, json={"name": "   "})

    assert bad_timezone.status_code == 422
    assert null_timezone.status_code == 422
    assert null_name.status_code == 422
    assert blank_name.status_code == 422


def test_organization_requires_authentication(client: TestClient) -> None:
    response = client.get(ORG)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_organization_updates_only_affect_the_callers_workspace(
    client: TestClient, register_user
) -> None:
    first = register_user()
    second = register_user(
        name="Bob",
        email="bob@example.com",
        organization_name="Second Academy",
    )

    updated = client.patch(
        ORG, headers=second.headers, json={"name": "Second Academy Renamed"}
    )

    assert updated.status_code == 200
    assert client.get(ORG, headers=first.headers).json()["name"] == "Verma Academy"
    assert client.get(ORG, headers=second.headers).json()["name"] == (
        "Second Academy Renamed"
    )


def test_meta_enums_require_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/meta/enums")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_meta_enums_return_documented_values(
    client: TestClient, register_user
) -> None:
    user = register_user()

    response = client.get("/api/v1/meta/enums", headers=user.headers)

    assert response.status_code == 200
    body = response.json()
    assert body["lead_status"] == [
        "new",
        "contacted",
        "qualified",
        "converted",
        "lost",
        "archived",
    ]
    assert body["lead_priority"] == ["low", "medium", "high", "urgent"]
    assert "website_form" in body["lead_source"]
    assert "phone" in body["lead_source"]
    assert "referral" in body["lead_source"]
    assert body["contact_method"] == ["email", "phone", "whatsapp", "sms"]
    assert "JEE" in body["course_suggestions"]
    assert body["follow_up_status"] == ["pending", "completed", "cancelled"]
