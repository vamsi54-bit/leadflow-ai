"""Password, token and hashing primitives."""

from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest

from app.core.errors import TokenExpiredError, UnauthorizedError
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_opaque_token,
    hash_identifier,
    hash_password,
    hash_token,
    password_needs_rehash,
    verify_dummy_password,
    verify_password,
)


def test_password_hash_is_argon2id_and_verifies() -> None:
    encoded = hash_password("supersecret1")

    assert encoded != "supersecret1"
    assert encoded.startswith("$argon2id$")
    assert verify_password("supersecret1", encoded)
    assert not verify_password("wrong-password1", encoded)
    assert not password_needs_rehash(encoded)


def test_dummy_verification_is_safe() -> None:
    verify_dummy_password("anything")
    verify_dummy_password("")


def test_access_token_round_trip(settings) -> None:
    user_id, organization_id, session_id = uuid4(), uuid4(), uuid4()
    token, expires_in = create_access_token(
        user_id=user_id,
        organization_id=organization_id,
        session_id=session_id,
        role="owner",
        settings=settings,
    )

    claims = decode_access_token(token, settings)

    assert claims.user_id == user_id
    assert claims.organization_id == organization_id
    assert claims.session_id == session_id
    assert claims.role == "owner"
    assert expires_in == settings.access_token_expire_minutes * 60


def test_expired_token_has_its_own_error(settings) -> None:
    token, _ = create_access_token(
        user_id=uuid4(),
        organization_id=uuid4(),
        session_id=uuid4(),
        role="owner",
        settings=settings,
        expires_delta=timedelta(seconds=-1),
    )

    with pytest.raises(TokenExpiredError):
        decode_access_token(token, settings)


def test_tampered_token_is_rejected(settings) -> None:
    token, _ = create_access_token(
        user_id=uuid4(),
        organization_id=uuid4(),
        session_id=uuid4(),
        role="owner",
        settings=settings,
    )

    with pytest.raises(UnauthorizedError):
        decode_access_token(f"{token}tampered", settings)


def test_opaque_tokens_and_hashes_are_stable() -> None:
    raw = generate_opaque_token()
    other = generate_opaque_token()

    assert raw != other
    assert len(raw) >= 40
    assert hash_token(raw) == hash_token(raw)
    assert len(hash_token(raw)) == 64
    assert hash_token(raw) != hash_token(other)


def test_identifier_hash_uses_the_secret() -> None:
    first = hash_identifier("203.0.113.10", secret="secret-a")
    second = hash_identifier("203.0.113.10", secret="secret-b")

    assert len(first) == 64
    assert first != second
