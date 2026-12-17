"""Authentication service: registration, login, sessions and password reset."""

from __future__ import annotations

import logging
import re
import secrets
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.automation.providers import EmailProvider, ProviderError, get_email_provider
from app.core.config import Settings
from app.core.errors import (
    AccountDisabledError,
    ConflictError,
    InvalidCredentialsError,
    InvalidResetTokenError,
    NotFoundError,
    TokenExpiredError,
    TokenReusedError,
    UnauthorizedError,
)
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_identifier,
    hash_password,
    hash_token,
    password_needs_rehash,
    verify_dummy_password,
    verify_password,
)
from app.database.types import utcnow
from app.models.auth import PasswordResetToken, UserSession
from app.models.enums import UserRole
from app.models.organization import Organization
from app.models.user import User
from app.schemas.auth import (
    AuthUser,
    LogoutRequest,
    ProfileUpdate,
    RegisterRequest,
    TokenPair,
)
from app.schemas.organization import OrganizationRead
from app.services.automations import provision_default_automations

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str
    expires_in: int
    session_id: UUID


def _session_fingerprint(ip_address: str | None, settings: Settings) -> str:
    return hash_identifier(ip_address or "unknown", secret=settings.jwt_secret_key)


def _issue_tokens(
    db: Session,
    user: User,
    settings: Settings,
    *,
    ip_address: str | None,
    user_agent: str | None,
    family_id: UUID | None = None,
) -> IssuedTokens:
    now = utcnow()
    raw_refresh = generate_opaque_token()
    session = UserSession(
        user_id=user.id,
        organization_id=user.organization_id,
        family_id=family_id or uuid4(),
        refresh_token_hash=hash_token(raw_refresh),
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
        user_agent=(user_agent or "")[:255] or None,
        ip_hash=_session_fingerprint(ip_address, settings),
        last_used_at=None,
    )
    db.add(session)
    db.flush()

    access_token, expires_in = create_access_token(
        user_id=user.id,
        organization_id=user.organization_id,
        session_id=session.id,
        role=user.role,
        settings=settings,
    )
    return IssuedTokens(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in=expires_in,
        session_id=session.id,
    )


def to_auth_user(user: User) -> AuthUser:
    return AuthUser(
        id=user.id,
        name=user.name,
        email=user.email,
        role=UserRole(user.role),
        organization=OrganizationRead.model_validate(user.organization),
        last_login_at=user.last_login_at,
    )


def _slug_for(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "workspace"
    return f"{base}-{secrets.token_hex(3)}"


def register(
    db: Session,
    payload: RegisterRequest,
    settings: Settings,
    *,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[User, IssuedTokens]:
    email = str(payload.email)
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise ConflictError("An account with this email already exists.")

    organization = Organization(
        name=payload.organization_name,
        display_name=payload.organization_name,
        slug=_slug_for(payload.organization_name),
        timezone="Asia/Kolkata",
        public_form_key=secrets.token_urlsafe(24),
        is_demo=False,
    )
    db.add(organization)
    db.flush()

    user = User(
        organization_id=organization.id,
        name=payload.name,
        email=email,
        password_hash=hash_password(payload.password),
        role=UserRole.OWNER.value,
        is_active=True,
    )
    db.add(user)
    db.flush()

    provision_default_automations(db, organization.id)
    tokens = _issue_tokens(
        db, user, settings, ip_address=ip_address, user_agent=user_agent
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("An account with this email already exists.") from exc

    return user, tokens


def login(
    db: Session,
    email: str,
    password: str,
    settings: Settings,
    *,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[User, IssuedTokens]:
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if user is None:
        verify_dummy_password(password)
        raise InvalidCredentialsError()
    if not verify_password(password, user.password_hash):
        raise InvalidCredentialsError()
    if not user.is_active:
        raise AccountDisabledError()

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)

    user.last_login_at = utcnow()
    tokens = _issue_tokens(
        db, user, settings, ip_address=ip_address, user_agent=user_agent
    )
    db.commit()
    return user, tokens


def find_refresh_session(db: Session, raw_token: str) -> UserSession | None:
    return db.scalar(
        select(UserSession).where(
            UserSession.refresh_token_hash == hash_token(raw_token)
        )
    )


def revoke_family(db: Session, family_id: UUID) -> None:
    db.execute(
        update(UserSession)
        .where(
            UserSession.family_id == family_id,
            UserSession.revoked_at.is_(None),
        )
        .values(revoked_at=utcnow())
    )


def revoke_all_sessions(db: Session, user_id: UUID) -> None:
    db.execute(
        update(UserSession)
        .where(
            UserSession.user_id == user_id,
            UserSession.revoked_at.is_(None),
        )
        .values(revoked_at=utcnow())
    )


def refresh(
    db: Session,
    raw_token: str,
    settings: Settings,
    *,
    ip_address: str | None,
    user_agent: str | None,
) -> TokenPair:
    session = find_refresh_session(db, raw_token)
    if session is None:
        raise UnauthorizedError("The refresh token is invalid.")

    now = utcnow()
    if session.revoked_at is not None:
        # Presenting a rotated token is a theft signal: kill the whole family.
        revoke_family(db, session.family_id)
        db.commit()
        raise TokenReusedError()

    if session.expires_at <= now:
        raise TokenExpiredError(
            "The refresh token has expired.",
        )

    user = db.get(User, session.user_id)
    if user is None:
        raise UnauthorizedError("The refresh token is invalid.")
    if not user.is_active:
        raise AccountDisabledError()

    session.revoked_at = now
    session.last_used_at = now
    tokens = _issue_tokens(
        db,
        user,
        settings,
        ip_address=ip_address,
        user_agent=user_agent,
        family_id=session.family_id,
    )
    session.replaced_by_id = tokens.session_id
    db.commit()

    return TokenPair(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        expires_in=tokens.expires_in,
    )


def logout(
    db: Session,
    user: User,
    current_session_id: UUID,
    payload: LogoutRequest | None,
) -> None:
    now = utcnow()
    if payload is not None and payload.all_devices:
        revoke_all_sessions(db, user.id)
    elif payload is not None and payload.refresh_token:
        session = find_refresh_session(db, payload.refresh_token)
        if session is not None and session.user_id == user.id:
            session.revoked_at = now
    else:
        session = db.get(UserSession, current_session_id)
        if session is not None and session.user_id == user.id:
            session.revoked_at = now
    db.commit()


def issue_password_reset_token(db: Session, user: User, settings: Settings) -> str:
    """Create a single-use token and invalidate any earlier unused token."""

    now = utcnow()
    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=now)
    )
    raw_token = generate_opaque_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=now + timedelta(minutes=settings.password_reset_expire_minutes),
        )
    )
    db.flush()
    return raw_token


def request_password_reset(
    db: Session,
    email: str,
    settings: Settings,
    *,
    provider: EmailProvider | None = None,
) -> None:
    """Always behave identically; only a real account receives a token.

    Delivery goes through the same provider abstraction as automation email.
    Any transport failure is logged with the provider error code but never
    surfaced to the caller, so the endpoint cannot be used to discover whether
    an account exists or whether its address is deliverable.
    """

    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if user is None or not user.is_active:
        logger.info("Password reset requested for an unknown or inactive account.")
        return

    raw_token = issue_password_reset_token(db, user, settings)
    db.commit()

    reset_link = (
        f"{settings.primary_frontend_origin}/reset-password?token={raw_token}"
    )
    if settings.app_env == "development":
        logger.warning(
            "Password reset link for %s (development console only): %s",
            user.email,
            reset_link,
        )

    emailer = provider or get_email_provider(settings)
    subject = "Reset your LeadFlow AI password"
    body = (
        f"Hello {user.name},\n\n"
        "Someone requested a password reset for your LeadFlow AI account. "
        "Open the link below to choose a new password:\n\n"
        f"{reset_link}\n\n"
        "This link can be used once and expires shortly. If you did not "
        "request it, you can ignore this email."
    )
    try:
        emailer.send(user.email, subject, body)
    except ProviderError as exc:
        logger.warning(
            "Password reset email could not be delivered for user %s: %s",
            user.id,
            exc.code,
        )
    except Exception:  # pragma: no cover - defensive; provider failures vary
        logger.exception(
            "Unexpected failure sending password reset email for user %s",
            user.id,
        )


def reset_password(db: Session, raw_token: str, new_password: str) -> None:
    record = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == hash_token(raw_token)
        )
    )
    now = utcnow()
    if (
        record is None
        or record.used_at is not None
        or record.expires_at <= now
    ):
        raise InvalidResetTokenError()

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise InvalidResetTokenError()

    user.password_hash = hash_password(new_password)
    record.used_at = now
    revoke_all_sessions(db, user.id)
    db.commit()


def update_profile(db: Session, user: User, payload: ProfileUpdate) -> User:
    if payload.name is not None:
        user.name = payload.name
    db.commit()
    db.refresh(user)
    return user


def current_user_or_404(db: Session, user_id: UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found.")
    return user


__all__ = [
    "IssuedTokens",
    "find_refresh_session",
    "issue_password_reset_token",
    "login",
    "logout",
    "refresh",
    "register",
    "request_password_reset",
    "reset_password",
    "revoke_all_sessions",
    "revoke_family",
    "to_auth_user",
    "update_profile",
]
