"""Authentication and authorization dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, RateLimitedError, UnauthorizedError
from app.core.rate_limit import RateLimiter
from app.core.security import decode_access_token
from app.database.session import get_db
from app.database.types import utcnow
from app.models.auth import UserSession
from app.models.enums import UserRole
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False, description="JWT access token")


@dataclass(frozen=True)
class Principal:
    """The authenticated caller, resolved from the token and the database."""

    user: User
    session_id: UUID
    organization_id: UUID
    role: str

    @property
    def user_id(self) -> UUID:
        return self.user.id

    @property
    def is_owner(self) -> bool:
        return self.role == UserRole.OWNER.value


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def client_user_agent(request: Request) -> str | None:
    value = request.headers.get("user-agent")
    return value[:255] if value else None


def enforce_rate_limit(
    request: Request,
    *,
    bucket: str,
    limit: int,
    window: timedelta,
) -> None:
    limiter = RateLimiter(request.app.state.session_factory)
    decision = limiter.consume(bucket, limit=limit, window=window)
    if decision.allowed:
        return
    raise RateLimitedError(
        retry_after=decision.retry_after,
        limit=decision.limit,
        remaining=0,
        reset_at=decision.reset_at.isoformat().replace("+00:00", "Z"),
    )


def get_current_principal(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
    db: Annotated[Session, Depends(get_db)],
) -> Principal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError(headers={"WWW-Authenticate": "Bearer"})

    settings = request.app.state.settings
    claims = decode_access_token(credentials.credentials, settings)

    user = db.get(User, claims.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError(
            "Authentication is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if user.organization_id != claims.organization_id:
        # A token must never be usable against a different workspace.
        raise UnauthorizedError(
            "Authentication is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    session = db.get(UserSession, claims.session_id)
    if (
        session is None
        or session.user_id != user.id
        or session.organization_id != user.organization_id
        or session.revoked_at is not None
        or session.expires_at <= utcnow()
    ):
        # Logout, revocation, expiry and stolen-token replay all land here.
        raise UnauthorizedError(
            "Authentication is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return Principal(
        user=user,
        session_id=claims.session_id,
        organization_id=user.organization_id,
        role=user.role,
    )


def get_active_principal(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
) -> Principal:
    """Authenticate first, then apply the per-user global request budget."""

    settings = request.app.state.settings
    enforce_rate_limit(
        request,
        bucket=f"auth:user:{principal.user_id}",
        limit=settings.authenticated_rate_limit_per_hour,
        window=timedelta(hours=1),
    )
    return principal


def require_owner(
    principal: Annotated[Principal, Depends(get_active_principal)],
) -> Principal:
    if not principal.is_owner:
        raise ForbiddenError("Only the workspace owner can perform this action.")
    return principal


__all__ = [
    "Principal",
    "bearer_scheme",
    "client_ip",
    "client_user_agent",
    "enforce_rate_limit",
    "get_active_principal",
    "get_current_principal",
    "require_owner",
]
