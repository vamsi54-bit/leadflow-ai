"""Authentication API: registration, login, sessions and password reset."""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import create_access_token
from app.database.types import utcnow
from app.models.auth import PasswordResetToken, UserSession
from app.models.automation import Automation
from app.models.user import User
from app.services import auth as auth_service

REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
REFRESH = "/api/v1/auth/refresh"
LOGOUT = "/api/v1/auth/logout"
ME = "/api/v1/auth/me"
FORGOT = "/api/v1/auth/password/forgot"
RESET = "/api/v1/auth/password/reset"


def _register_payload(
    *,
    name: str = "Asha Verma",
    email: str = "asha@example.com",
    password: str = "supersecret1",
    organization_name: str = "Verma Academy",
) -> dict[str, str]:
    return {
        "name": name,
        "email": email,
        "password": password,
        "organization_name": organization_name,
    }


def test_register_creates_workspace_owner_and_automations(
    client: TestClient, app: FastAPI
) -> None:
    response = client.post(REGISTER, json=_register_payload())

    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == app.state.settings.access_token_expire_minutes * 60
    assert body["user"]["role"] == "owner"
    assert body["user"]["email"] == "asha@example.com"
    assert body["user"]["organization"]["name"] == "Verma Academy"
    assert body["user"]["organization"]["display_name"] == "Verma Academy"
    assert body["user"]["organization"]["is_demo"] is False
    assert "password" not in body["user"]
    assert "password_hash" not in body["user"]

    with app.state.session_factory() as db:
        user = db.get(User, UUID(body["user"]["id"]))
        assert user is not None
        assert user.password_hash != "supersecret1"
        assert user.password_hash.startswith("$argon2id$")
        organization = user.organization
        assert organization.public_form_key
        assert organization.slug.startswith("verma-academy-")
        automations = db.scalars(
            select(Automation).where(Automation.organization_id == organization.id)
        ).all()
        assert len(automations) == 5
        enabled = {item.key for item in automations if item.is_enabled}
        assert enabled == {"new_lead_acknowledgement", "owner_new_lead_alert"}
        sessions = db.scalars(
            select(UserSession).where(UserSession.user_id == user.id)
        ).all()
        assert len(sessions) == 1
        assert sessions[0].refresh_token_hash != body["refresh_token"]


def test_duplicate_email_is_rejected(client: TestClient) -> None:
    first = client.post(REGISTER, json=_register_payload())
    second = client.post(
        REGISTER,
        json=_register_payload(name="Another Owner"),
    )

    assert first.status_code == 201
    assert second.status_code == 409
    error = second.json()["error"]
    assert error["code"] == "conflict"
    assert "already exists" in error["message"]


def test_registration_rejects_weak_password_and_invalid_email(
    client: TestClient,
) -> None:
    weak = client.post(
        REGISTER, json=_register_payload(password="allletters")
    )
    invalid = client.post(
        REGISTER, json=_register_payload(email="not-an-email")
    )

    assert weak.status_code == 422
    assert weak.json()["error"]["code"] == "validation_error"
    assert invalid.status_code == 422


def test_login_returns_tokens_and_sets_last_login(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()

    response = client.post(
        LOGIN, json={"email": user.email, "password": user.password}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["id"] == user.id
    assert body["access_token"] != user.access_token
    assert body["refresh_token"] != user.refresh_token

    with app.state.session_factory() as db:
        row = db.get(User, UUID(user.id))
        assert row is not None and row.last_login_at is not None
        sessions = db.scalars(
            select(UserSession).where(UserSession.user_id == row.id)
        ).all()
        assert len(sessions) == 2


def test_invalid_login_does_not_reveal_whether_the_email_exists(
    client: TestClient, register_user
) -> None:
    user = register_user()

    wrong_password = client.post(
        LOGIN, json={"email": user.email, "password": "wrongpassword1"}
    )
    unknown_email = client.post(
        LOGIN, json={"email": "nobody@example.com", "password": "wrongpassword1"}
    )

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json()["error"]["code"] == "invalid_credentials"
    assert unknown_email.json()["error"]["code"] == "invalid_credentials"
    assert (
        wrong_password.json()["error"]["message"]
        == unknown_email.json()["error"]["message"]
    )


def test_disabled_account_cannot_log_in(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    with app.state.session_factory() as db:
        row = db.get(User, UUID(user.id))
        row.is_active = False
        db.commit()

    response = client.post(
        LOGIN, json={"email": user.email, "password": user.password}
    )

    assert response.status_code == 403
    assert response.json()["error"]["message"] == "Account is disabled."


def test_protected_routes_require_a_token(client: TestClient) -> None:
    response = client.get(ME)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    assert response.headers["www-authenticate"] == "Bearer"


def test_invalid_token_is_rejected(client: TestClient) -> None:
    response = client.get(ME, headers={"Authorization": "Bearer not-a-token"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_expired_access_token_reports_token_expired(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    with app.state.session_factory() as db:
        session = db.scalar(
            select(UserSession).where(UserSession.user_id == UUID(user.id))
        )
        token, _ = create_access_token(
            user_id=UUID(user.id),
            organization_id=UUID(user.organization_id),
            session_id=session.id,
            role="owner",
            settings=app.state.settings,
            expires_delta=timedelta(seconds=-1),
        )

    response = client.get(ME, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "token_expired"


def test_me_returns_user_and_profile_update_works(
    client: TestClient, register_user
) -> None:
    user = register_user()

    me = client.get(ME, headers=user.headers)
    updated = client.patch(ME, headers=user.headers, json={"name": "Asha V."})

    assert me.status_code == 200
    assert me.json()["organization"]["id"] == user.organization_id
    assert "slug" in me.json()["organization"]
    assert updated.status_code == 200
    assert updated.json()["name"] == "Asha V."
    assert client.get(ME, headers=user.headers).json()["name"] == "Asha V."


def test_refresh_rotates_and_reuse_revokes_the_family(
    client: TestClient, register_user
) -> None:
    user = register_user()

    rotated = client.post(REFRESH, json={"refresh_token": user.refresh_token})
    assert rotated.status_code == 200
    new_refresh = rotated.json()["refresh_token"]
    new_access = rotated.json()["access_token"]
    assert new_refresh != user.refresh_token
    assert client.get(
        ME, headers={"Authorization": f"Bearer {new_access}"}
    ).status_code == 200

    reused = client.post(REFRESH, json={"refresh_token": user.refresh_token})
    assert reused.status_code == 401
    assert reused.json()["error"]["code"] == "token_reused"

    after_family_revocation = client.post(
        REFRESH, json={"refresh_token": new_refresh}
    )
    assert after_family_revocation.status_code == 401
    assert after_family_revocation.json()["error"]["code"] == "token_reused"


def test_refresh_rejects_an_access_token(client: TestClient, register_user) -> None:
    user = register_user()

    response = client.post(REFRESH, json={"refresh_token": user.access_token})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_logout_revokes_the_refresh_token(
    client: TestClient, register_user
) -> None:
    user = register_user()

    response = client.post(
        LOGOUT,
        headers=user.headers,
        json={"refresh_token": user.refresh_token},
    )

    assert response.status_code == 204
    refresh = client.post(REFRESH, json={"refresh_token": user.refresh_token})
    assert refresh.status_code == 401
    assert refresh.json()["error"]["code"] == "token_reused"


def test_logout_revokes_the_access_token(
    client: TestClient, register_user
) -> None:
    user = register_user()

    response = client.post(LOGOUT, headers=user.headers, json={})

    assert response.status_code == 204
    after = client.get(ME, headers=user.headers)
    assert after.status_code == 401
    assert after.json()["error"]["code"] == "unauthorized"


def test_expired_refresh_token_is_rejected(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    with app.state.session_factory() as db:
        session = db.scalar(
            select(UserSession).where(UserSession.user_id == UUID(user.id))
        )
        session.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()

    response = client.post(REFRESH, json={"refresh_token": user.refresh_token})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "token_expired"


def test_logout_all_devices_revokes_every_session(
    client: TestClient, register_user
) -> None:
    user = register_user()
    second = client.post(
        LOGIN, json={"email": user.email, "password": user.password}
    ).json()

    response = client.post(
        LOGOUT, headers=user.headers, json={"all_devices": True}
    )

    assert response.status_code == 204
    for token in (user.refresh_token, second["refresh_token"]):
        result = client.post(REFRESH, json={"refresh_token": token})
        assert result.status_code == 401
        assert result.json()["error"]["code"] == "token_reused"


def test_logout_without_a_body_revokes_the_current_session(
    client: TestClient, register_user
) -> None:
    user = register_user()

    response = client.post(LOGOUT, headers=user.headers)

    assert response.status_code == 204
    refresh = client.post(REFRESH, json={"refresh_token": user.refresh_token})
    assert refresh.status_code == 401


def test_forgot_password_is_enumeration_safe(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()

    known = client.post(FORGOT, json={"email": user.email})
    unknown = client.post(FORGOT, json={"email": "nobody@example.com"})

    assert known.status_code == 202
    assert unknown.status_code == 202
    assert known.json() == unknown.json()
    assert "token" not in known.text.lower()

    with app.state.session_factory() as db:
        tokens = db.scalars(
            select(PasswordResetToken).where(
                PasswordResetToken.user_id == UUID(user.id)
            )
        ).all()
        assert len(tokens) == 1
        assert tokens[0].used_at is None


def test_reset_rejects_invalid_expired_and_used_tokens(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()

    invalid = client.post(
        RESET, json={"token": "x" * 40, "password": "newpassword1"}
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "validation_error"
    assert invalid.json()["error"]["details"][0]["field"] == "token"

    with app.state.session_factory() as db:
        row = db.get(User, UUID(user.id))
        raw = auth_service.issue_password_reset_token(
            db, row, app.state.settings
        )
        record = db.scalar(
            select(PasswordResetToken).where(
                PasswordResetToken.user_id == UUID(user.id)
            )
        )
        record.expires_at = utcnow() - timedelta(minutes=1)
        db.commit()

    expired = client.post(
        RESET, json={"token": raw, "password": "newpassword1"}
    )
    assert expired.status_code == 422

    with app.state.session_factory() as db:
        row = db.get(User, UUID(user.id))
        raw = auth_service.issue_password_reset_token(
            db, row, app.state.settings
        )
        db.commit()

    first = client.post(
        RESET, json={"token": raw, "password": "newpassword1"}
    )
    second = client.post(
        RESET, json={"token": raw, "password": "anotherpassword1"}
    )
    assert first.status_code == 204
    assert second.status_code == 422


def test_password_reset_changes_the_password_and_revokes_sessions(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    with app.state.session_factory() as db:
        row = db.get(User, UUID(user.id))
        raw = auth_service.issue_password_reset_token(
            db, row, app.state.settings
        )
        db.commit()

    response = client.post(
        RESET, json={"token": raw, "password": "brandnewpass1"}
    )
    assert response.status_code == 204

    old_login = client.post(
        LOGIN, json={"email": user.email, "password": user.password}
    )
    new_login = client.post(
        LOGIN, json={"email": user.email, "password": "brandnewpass1"}
    )
    revoked_refresh = client.post(
        REFRESH, json={"refresh_token": user.refresh_token}
    )

    assert old_login.status_code == 401
    assert new_login.status_code == 200
    assert revoked_refresh.status_code == 401
    assert revoked_refresh.json()["error"]["code"] == "token_reused"


def test_login_rate_limit_returns_429(
    client: TestClient, register_user
) -> None:
    user = register_user()
    payload = {"email": user.email, "password": "wrongpassword1"}

    for _ in range(10):
        assert client.post(LOGIN, json=payload).status_code == 401

    limited = client.post(LOGIN, json=payload)

    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"
    assert "retry-after" in limited.headers
    assert limited.headers["x-ratelimit-remaining"] == "0"


def test_register_rate_limit_returns_429(client: TestClient) -> None:
    for index in range(5):
        response = client.post(
            REGISTER,
            json=_register_payload(
                email=f"owner{index}@example.com",
                organization_name=f"Academy {index}",
            ),
        )
        assert response.status_code == 201

    limited = client.post(
        REGISTER,
        json=_register_payload(
            email="owner5@example.com", organization_name="Academy 5"
        ),
    )

    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"


def test_forgot_password_rate_limit_returns_429(client: TestClient) -> None:
    payload = {"email": "nobody@example.com"}

    for _ in range(3):
        assert client.post(FORGOT, json=payload).status_code == 202

    limited = client.post(FORGOT, json=payload)

    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"
