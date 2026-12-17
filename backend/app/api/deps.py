"""Authentication and authorization dependencies."""

from __future__ import annotations

import ipaddress
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, RateLimitedError, UnauthorizedError
from app.core.rate_limit import RateLimiter, RateLimitRule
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


def _parse_ip(value: str | None) -> str | None:
    if not value:
        return None
    candidate = value.strip()
    if not candidate:
        return None
    # X-Forwarded-For may carry a quoted value or an IPv4-mapped IPv6 address.
    candidate = candidate.strip('"')
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def resolve_client_ip(
    peer: str | None,
    forwarded_for: str | None,
    *,
    trusted_proxy_hops: int,
) -> str:
    """Resolve the client address without trusting attacker-controlled hops.

    Render (and most reverse proxies) append the address they observed to
    ``X-Forwarded-For``. Taking the leftmost value - Uvicorn's
    ``--forwarded-allow-ips="*"`` behaviour - lets a client choose its own
    rate-limit bucket by sending a forged header. Instead we count from the
    right and skip exactly the number of trusted proxy hops configured for the
    deployment. With ``TRUSTED_PROXY_HOPS=1`` on Render, the rightmost value is
    the address Render appended and cannot be spoofed by the caller.
    """

    if trusted_proxy_hops > 0 and forwarded_for:
        hops = [
            part.strip()
            for part in forwarded_for.split(",")
            if part.strip()
        ]
        if len(hops) >= trusted_proxy_hops:
            candidate = _parse_ip(hops[-trusted_proxy_hops])
            if candidate is not None:
                return candidate

    return _parse_ip(peer) or "unknown"


def client_ip(request: Request) -> str:
    settings = request.app.state.settings
    return resolve_client_ip(
        request.client.host if request.client else None,
        request.headers.get("x-forwarded-for"),
        trusted_proxy_hops=settings.trusted_proxy_hops,
    )


def client_user_agent(request: Request) -> str | None:
    value = request.headers.get("user-agent")
    return value[:255] if value else None


def enforce_rate_limits(
    request: Request, rules: Sequence[RateLimitRule]
) -> None:
    limiter = RateLimiter(request.app.state.session_factory)
    decision = limiter.consume_many(rules)
    if decision.allowed:
        return
    raise RateLimitedError(
        retry_after=decision.retry_after,
        limit=decision.limit,
        remaining=0,
        reset_at=decision.reset_at.isoformat().replace("+00:00", "Z"),
    )


def enforce_rate_limit(
    request: Request,
    *,
    bucket: str,
    limit: int,
    window: timedelta,
) -> None:
    enforce_rate_limits(
        request,
        [RateLimitRule(bucket=bucket, limit=limit, window=window)],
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
    "enforce_rate_limits",
    "get_active_principal",
    "get_current_principal",
    "require_owner",
    "resolve_client_ip",
]
