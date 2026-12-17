"""Production-hardening regressions: proxy trust, idempotency, email safety,
retention and request-body ceilings."""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.deps import resolve_client_ip
from app.automation.engine import process_tick
from app.automation.providers import DeliveryResult
from app.core.config import Settings
from app.core.rate_limit import RateLimiter
from app.database.types import utcnow
from app.models.automation import Automation, AutomationRun
from app.models.email_suppression import EmailSuppression
from app.models.enums import NotificationStatus
from app.models.lead import Lead
from app.models.notification import Notification
from app.models.organization import Organization
from app.models.rate_limit import RateLimitEvent
from app.services import auth as auth_service
from app.services.email_safety import (
    email_send_rules,
    is_suppressed,
    suppress_email,
)
from app.services.retention import purge_expired_records

LEADS = "/api/v1/leads"


def _lead_payload(email: str = "idem@example.com") -> dict[str, object]:
    return {
        "name": "Idempotent Lead",
        "email": email,
        "course_interest": "JEE",
        "source": "website_form",
    }


class _CapturingProvider:
    name = "capturing"

    def __init__(self) -> None:
        self.messages: list[tuple[str, str, str]] = []

    def send(self, recipient: str, subject: str, body: str) -> DeliveryResult:
        self.messages.append((recipient, subject, body))
        return DeliveryResult(
            status=NotificationStatus.SENT, provider=self.name
        )


# ---------------------------------------------------------------------------
# H1: trusted proxy address resolution
# ---------------------------------------------------------------------------


def test_forwarded_for_is_ignored_without_trusted_proxies() -> None:
    assert (
        resolve_client_ip(
            "203.0.113.10",
            "198.51.100.1, 203.0.113.10",
            trusted_proxy_hops=0,
        )
        == "203.0.113.10"
    )


def test_rightmost_forwarded_hop_is_used_for_one_trusted_proxy() -> None:
    # A caller controls everything to the left of the address Render appended.
    assert (
        resolve_client_ip(
            "10.0.0.5",
            "1.2.3.4, 198.51.100.77, 203.0.113.9",
            trusted_proxy_hops=1,
        )
        == "203.0.113.9"
    )
    assert (
        resolve_client_ip(
            "10.0.0.5",
            "1.2.3.4, 198.51.100.77, 10.0.0.9",
            trusted_proxy_hops=2,
        )
        == "198.51.100.77"
    )


def test_forwarded_for_falls_back_to_peer_when_malformed() -> None:
    assert (
        resolve_client_ip(
            "203.0.113.10", "not-an-ip", trusted_proxy_hops=1
        )
        == "203.0.113.10"
    )
    assert (
        resolve_client_ip(
            "203.0.113.10", "1.1.1.1", trusted_proxy_hops=2
        )
        == "203.0.113.10"
    )


def test_forged_forwarded_for_does_not_escape_the_ip_limit(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    with app.state.session_factory() as db:
        organization = db.get(Organization, UUID(user.organization_id))
        assert organization is not None
        form_key = organization.public_form_key

    for index in range(5):
        response = client.post(
            f"/api/v1/public/forms/{form_key}/enquiries",
            headers={"X-Forwarded-For": f"198.51.100.{index}"},
            json={
                "name": f"Spoof {index}",
                "email": f"spoof{index}@example.com",
                "phone": f"+9198765432{index:02d}",
            },
        )
        assert response.status_code == 201, response.text

    limited = client.post(
        f"/api/v1/public/forms/{form_key}/enquiries",
        headers={"X-Forwarded-For": "198.51.100.250"},
        json={
            "name": "Spoof blocked",
            "email": "spoof-blocked@example.com",
            "phone": "+919876543299",
        },
    )
    assert limited.status_code == 429


# ---------------------------------------------------------------------------
# H2: identifier limits, suppression and daily caps
# ---------------------------------------------------------------------------


def test_identifier_limit_is_atomic_with_the_ip_bucket(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    with app.state.session_factory() as db:
        organization = db.get(Organization, UUID(user.organization_id))
        assert organization is not None
        form_key = organization.public_form_key

    for index in range(3):
        response = client.post(
            f"/api/v1/public/forms/{form_key}/enquiries",
            json={
                "name": f"Repeat {index}",
                "email": "repeat@example.com",
                "phone": "+919876543210",
                "message": f"Message {index}",
            },
        )
        assert response.status_code == 201, response.text

    blocked = client.post(
        f"/api/v1/public/forms/{form_key}/enquiries",
        json={
            "name": "Repeat blocked",
            "email": "repeat@example.com",
            "phone": "+919876543210",
        },
    )
    assert blocked.status_code == 429

    identifier_bucket = (
        "public:enquiry:identifier:"
        f"{RateLimiter.hash_identifier('repeat@example.com|+919876543210')}"
    )
    ip_bucket = (
        "public:enquiry:"
        f"{RateLimiter.hash_identifier('unknown')}"
    )
    with app.state.session_factory() as db:
        identifier_events = db.scalar(
            select(func.count())
            .select_from(RateLimitEvent)
            .where(RateLimitEvent.bucket == identifier_bucket)
        )
        ip_events = db.scalar(
            select(func.count())
            .select_from(RateLimitEvent)
            .where(RateLimitEvent.bucket == ip_bucket)
        )
    assert identifier_events == 3
    # The rejected batch must not have spent the IP budget.
    assert ip_events == 3


def test_suppression_is_workspace_scoped_and_idempotent(db) -> None:
    with db.session() as session:
        first = Organization(
            name="First",
            display_name="First",
            slug="first",
            timezone="Asia/Kolkata",
            public_form_key="first-form-key-000000000000",
            is_demo=False,
        )
        second = Organization(
            name="Second",
            display_name="Second",
            slug="second",
            timezone="Asia/Kolkata",
            public_form_key="second-form-key-00000000000",
            is_demo=False,
        )
        session.add_all([first, second])
        session.commit()
        first_id, second_id = first.id, second.id

        assert not is_suppressed(session, first_id, "Bounce@Example.com")
        suppress_email(
            session,
            "Bounce@Example.com",
            organization_id=first_id,
            reason="bounce",
        )
        suppress_email(
            session,
            "bounce@example.com",
            organization_id=first_id,
            reason="duplicate",
        )
        session.commit()

        assert is_suppressed(session, first_id, "bounce@example.com")
        assert not is_suppressed(session, second_id, "bounce@example.com")
        rows = session.scalars(select(EmailSuppression)).all()
        assert len(rows) == 1

        suppress_email(session, "global@example.com", reason="complaint")
        session.commit()
        assert is_suppressed(session, first_id, "global@example.com")
        assert is_suppressed(session, second_id, "global@example.com")


def test_email_daily_caps_are_additive_and_atomic(db) -> None:
    with db.session() as session:
        organization = Organization(
            name="Caps",
            display_name="Caps",
            slug="caps",
            timezone="Asia/Kolkata",
            public_form_key="caps-form-key-0000000000000",
            is_demo=False,
        )
        session.add(organization)
        session.commit()
        organization_id = organization.id

    caps = Settings(
        email_rate_limit_per_recipient_per_day=1,
        email_rate_limit_per_workspace_per_day=10,
        email_rate_limit_global_per_day=10,
    )
    limiter = RateLimiter(db.session_factory)
    rules = email_send_rules(
        caps,
        organization_id=organization_id,
        recipient="person@example.com",
    )

    assert limiter.consume_many(rules).allowed is True
    assert limiter.consume_many(rules).allowed is False

    with db.session() as session:
        workspace_events = session.scalar(
            select(func.count())
            .select_from(RateLimitEvent)
            .where(
                RateLimitEvent.bucket == f"email:workspace:{organization_id}"
            )
        )
    # The rejected second batch consumed no workspace or global slot.
    assert workspace_events == 1


def test_suppressed_recipient_is_skipped_without_calling_provider(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    response = client.post(
        LEADS,
        headers=user.headers,
        json=_lead_payload("suppressed@example.com"),
    )
    assert response.status_code == 201, response.text
    lead_id = UUID(response.json()["id"])

    with app.state.session_factory() as db:
        suppress_email(
            db,
            "suppressed@example.com",
            organization_id=UUID(user.organization_id),
            reason="bounce",
        )
        db.commit()

    provider = _CapturingProvider()
    process_tick(
        app.state.session_factory,
        app.state.settings,
        provider=provider,
    )

    with app.state.session_factory() as db:
        acknowledgement = db.scalar(
            select(AutomationRun)
            .join(Automation)
            .where(
                AutomationRun.lead_id == lead_id,
                Automation.key == "new_lead_acknowledgement",
            )
        )
        assert acknowledgement is not None
        assert acknowledgement.status == "skipped"
        assert acknowledgement.skip_reason == "recipient_suppressed"
        notification = db.scalar(
            select(Notification).where(
                Notification.lead_id == lead_id,
                Notification.recipient == "suppressed@example.com",
            )
        )
        assert notification is not None
        assert notification.status == "suppressed"

    assert all(
        recipient != "suppressed@example.com"
        for recipient, _subject, _body in provider.messages
    )


def test_workspace_daily_cap_stops_further_sends(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    response = client.post(
        LEADS,
        headers=user.headers,
        json=_lead_payload("cap@example.com"),
    )
    assert response.status_code == 201, response.text
    lead_id = UUID(response.json()["id"])

    settings = app.state.settings.model_copy(
        update={"email_rate_limit_per_workspace_per_day": 1}
    )
    provider = _CapturingProvider()
    process_tick(
        app.state.session_factory,
        settings,
        provider=provider,
    )

    assert len(provider.messages) == 1
    with app.state.session_factory() as db:
        skipped = db.scalars(
            select(AutomationRun).where(
                AutomationRun.lead_id == lead_id,
                AutomationRun.status == "skipped",
            )
        ).all()
        assert skipped
        assert any(
            run.skip_reason == "email_rate_limited" for run in skipped
        )
        notifications = db.scalars(
            select(Notification).where(Notification.lead_id == lead_id)
        ).all()
        assert any(item.status == "suppressed" for item in notifications)


# ---------------------------------------------------------------------------
# Idempotency
# ---------------------------------------------------------------------------


def test_lead_idempotency_replays_the_stored_response(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    headers = {**user.headers, "Idempotency-Key": "lead-abc-123"}

    first = client.post(LEADS, headers=headers, json=_lead_payload())
    second = client.post(LEADS, headers=headers, json=_lead_payload())

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert second.headers["Idempotent-Replay"] == "true"
    assert second.json()["id"] == first.json()["id"]

    with app.state.session_factory() as db:
        count = db.scalar(select(func.count()).select_from(Lead))
    assert count == 1


def test_idempotency_key_reuse_with_different_body_is_a_conflict(
    client: TestClient, register_user
) -> None:
    user = register_user()
    headers = {**user.headers, "Idempotency-Key": "lead-conflict-1"}

    first = client.post(LEADS, headers=headers, json=_lead_payload())
    assert first.status_code == 201, first.text

    second = client.post(
        LEADS,
        headers=headers,
        json=_lead_payload("different@example.com"),
    )
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "conflict"


def test_invalid_idempotency_key_is_rejected(client: TestClient, register_user) -> None:
    user = register_user()
    response = client.post(
        LEADS,
        headers={**user.headers, "Idempotency-Key": "bad key!"},
        json=_lead_payload(),
    )
    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "validation_error"
    assert body["details"][0]["field"] == "Idempotency-Key"


def test_public_enquiry_idempotency_replays_the_same_receipt(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    with app.state.session_factory() as db:
        organization = db.get(Organization, UUID(user.organization_id))
        assert organization is not None
        form_key = organization.public_form_key

    payload = {
        "name": "Public Retry",
        "email": "retry@example.com",
        "phone": "+919876543210",
    }
    headers = {"Idempotency-Key": "public-abc-1"}

    first = client.post(
        f"/api/v1/public/forms/{form_key}/enquiries",
        headers=headers,
        json=payload,
    )
    second = client.post(
        f"/api/v1/public/forms/{form_key}/enquiries",
        headers=headers,
        json=payload,
    )

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert second.headers["Idempotent-Replay"] == "true"
    assert second.json()["reference"] == first.json()["reference"]
    assert second.json()["duplicate"] is False

    with app.state.session_factory() as db:
        count = db.scalar(select(func.count()).select_from(Lead))
    assert count == 1


# ---------------------------------------------------------------------------
# H3: password-reset delivery
# ---------------------------------------------------------------------------


def test_password_reset_uses_the_email_provider(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    provider = _CapturingProvider()

    with app.state.session_factory() as db:
        auth_service.request_password_reset(
            db,
            user.email,
            app.state.settings,
            provider=provider,
        )

    assert len(provider.messages) == 1
    recipient, subject, body = provider.messages[0]
    assert recipient == user.email
    assert "password" in subject.lower()
    assert app.state.settings.primary_frontend_origin in body
    assert "/reset-password?token=" in body


def test_password_reset_for_unknown_account_sends_nothing(
    client: TestClient, app: FastAPI
) -> None:
    provider = _CapturingProvider()
    with app.state.session_factory() as db:
        auth_service.request_password_reset(
            db,
            "nobody@example.com",
            app.state.settings,
            provider=provider,
        )
    assert provider.messages == []


# ---------------------------------------------------------------------------
# Medium: retention and request-body ceilings
# ---------------------------------------------------------------------------


def test_retention_purges_expired_records_only(
    client: TestClient, app: FastAPI, register_user
) -> None:
    user = register_user()
    old_lead = client.post(
        LEADS,
        headers=user.headers,
        json=_lead_payload("old@example.com"),
    )
    active_lead = client.post(
        LEADS,
        headers=user.headers,
        json=_lead_payload("active@example.com"),
    )
    assert old_lead.status_code == 201
    assert active_lead.status_code == 201

    now = utcnow()
    with app.state.session_factory() as db:
        lead = db.get(Lead, UUID(old_lead.json()["id"]))
        assert lead is not None
        lead.deleted_at = now - timedelta(days=90)
        db.add(
            Notification(
                organization_id=UUID(user.organization_id),
                lead_id=lead.id,
                recipient="old@example.com",
                status="sent",
                created_at=now - timedelta(days=800),
            )
        )
        db.commit()

    settings = app.state.settings
    with app.state.session_factory() as db:
        result = purge_expired_records(db, settings, now=now)

    assert result.leads == 1
    assert result.notifications == 1

    with app.state.session_factory() as db:
        assert db.get(Lead, UUID(old_lead.json()["id"])) is None
        assert db.get(Lead, UUID(active_lead.json()["id"])) is not None


def test_oversized_request_body_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        content=b"{" + b"a" * 70_000 + b"}",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"
    assert "x-request-id" in response.headers


def test_public_request_body_has_a_smaller_ceiling(client: TestClient) -> None:
    response = client.post(
        "/api/v1/public/forms/unknown/enquiries",
        content=b"{" + b"a" * 20_000 + b"}",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"
