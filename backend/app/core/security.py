"""Password hashing, opaque tokens and JWT access tokens.

Everything cryptographic lives here so routes and services never touch a hash,
a signing key or a token format directly. The primitives are deliberately
small: argon2id for passwords, SHA-256 for high-entropy opaque tokens, and an
HMAC-SHA-256 fingerprint for IP addresses.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import Settings
from app.core.errors import TokenExpiredError, UnauthorizedError

# 64 MiB, three passes, four lanes: the configuration recorded in
# docs/ARCHITECTURE.md. It is intentionally expensive to make offline guessing
# costly while staying usable on a small development machine.
_PASSWORD_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=64 * 1024,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)

# Verifying a fixed hash when the account does not exist equalises response
# time, so an attacker cannot enumerate emails by measuring latency.
_DUMMY_PASSWORD_HASH = _PASSWORD_HASHER.hash("leadflow-dummy-password-not-used")

JWT_ISSUER = "leadflow-ai"
ACCESS_TOKEN_TYPE = "access"
REFRESH_TOKEN_BYTES = 32


@dataclass(frozen=True)
class AccessTokenClaims:
    user_id: UUID
    organization_id: UUID
    session_id: UUID
    role: str
    jti: UUID


def hash_password(password: str) -> str:
    """Return an argon2id encoded hash (salt and parameters included)."""

    return _PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Constant-time password verification that never raises on bad input."""

    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


def verify_dummy_password(password: str) -> None:
    """Burn the same work as a real verification for an unknown account."""

    verify_password(password, _DUMMY_PASSWORD_HASH)


def password_needs_rehash(password_hash: str) -> bool:
    return _PASSWORD_HASHER.check_needs_rehash(password_hash)


def generate_opaque_token() -> str:
    """Generate a refresh/reset token with 256 bits of entropy."""

    return secrets.token_urlsafe(REFRESH_TOKEN_BYTES)


def hash_token(token: str) -> str:
    """Store only a SHA-256 fingerprint of an opaque token."""

    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_identifier(value: str, *, secret: str) -> str:
    """Hash an IP address with a server-side secret (HMAC-SHA-256)."""

    return hmac.new(
        secret.encode("utf-8"), value.strip().lower().encode("utf-8"), hashlib.sha256
    ).hexdigest()


def create_access_token(
    *,
    user_id: UUID,
    organization_id: UUID,
    session_id: UUID,
    role: str,
    settings: Settings,
    expires_delta: timedelta | None = None,
) -> tuple[str, int]:
    """Sign a short-lived access token and return it with its lifetime."""

    now = datetime.now(UTC)
    lifetime = expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    expires_at = now + lifetime
    payload = {
        "sub": str(user_id),
        "org": str(organization_id),
        "role": role,
        "sid": str(session_id),
        "jti": str(uuid4()),
        "type": ACCESS_TOKEN_TYPE,
        "iss": JWT_ISSUER,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, max(1, int(lifetime.total_seconds()))


def decode_access_token(token: str, settings: Settings) -> AccessTokenClaims:
    """Verify and parse an access token.

    Expired tokens raise ``token_expired`` so the client knows to refresh;
    every other failure raises a generic 401.
    """

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={
                "require": ["exp", "iat", "sub", "org", "sid", "type"],
                "verify_iss": True,
            },
            issuer=JWT_ISSUER,
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenExpiredError() from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError(
            "The access token is invalid.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if payload.get("type") != ACCESS_TOKEN_TYPE:
        raise UnauthorizedError(
            "The access token is invalid.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        return AccessTokenClaims(
            user_id=UUID(str(payload["sub"])),
            organization_id=UUID(str(payload["org"])),
            session_id=UUID(str(payload["sid"])),
            role=str(payload.get("role", "")),
            jti=UUID(str(payload["jti"])) if payload.get("jti") else uuid4(),
        )
    except (KeyError, ValueError) as exc:
        raise UnauthorizedError(
            "The access token is invalid.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


__all__ = [
    "ACCESS_TOKEN_TYPE",
    "AccessTokenClaims",
    "JWT_ISSUER",
    "create_access_token",
    "decode_access_token",
    "generate_opaque_token",
    "hash_identifier",
    "hash_password",
    "hash_token",
    "password_needs_rehash",
    "verify_dummy_password",
    "verify_password",
]
