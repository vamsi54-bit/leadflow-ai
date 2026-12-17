"""Retry-safe writes using a client-supplied ``Idempotency-Key``.

A reservation row is committed before the business operation starts. The
unique ``(organization_id, endpoint, key)`` constraint means two concurrent
retries cannot both create a lead or enquiry; the loser either replays the
stored response or receives ``409 conflict`` while the winner is still running.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ConflictError, FieldValidationError
from app.database.types import utcnow
from app.models.idempotency import IdempotencyKey

_KEY_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


@dataclass(frozen=True)
class Replay:
    status_code: int
    body: dict[str, Any]


def normalise_key(raw: str) -> str:
    key = raw.strip()
    if not _KEY_PATTERN.fullmatch(key):
        raise FieldValidationError(
            details=[
                {
                    "field": "Idempotency-Key",
                    "issue": (
                        "Use 1-128 letters, digits, dots, colons, underscores "
                        "or hyphens."
                    ),
                    "type": "value_error",
                }
            ]
        )
    return key


def request_hash(payload: Mapping[str, Any]) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _find(
    db: Session, organization_id: UUID, endpoint: str, key: str
) -> IdempotencyKey | None:
    return db.scalar(
        select(IdempotencyKey).where(
            IdempotencyKey.organization_id == organization_id,
            IdempotencyKey.endpoint == endpoint,
            IdempotencyKey.key == key,
        )
    )


def begin(
    db: Session,
    *,
    organization_id: UUID,
    endpoint: str,
    key: str,
    request_hash_value: str,
    settings: Settings,
) -> tuple[Replay | None, IdempotencyKey | None]:
    """Return a replay, or reserve the key for a new operation.

    The returned reservation must be passed to :func:`complete` or
    :func:`abort`.
    """

    now = utcnow()
    record = _find(db, organization_id, endpoint, key)
    if record is not None and record.expires_at <= now:
        db.delete(record)
        db.commit()
        record = None

    if record is not None:
        if record.request_hash != request_hash_value:
            raise ConflictError(
                "This Idempotency-Key was already used with a different request."
            )
        if record.response_status == 0:
            raise ConflictError(
                "A request with this Idempotency-Key is still in progress."
            )
        return (
            Replay(
                status_code=record.response_status,
                body=dict(record.response_body or {}),
            ),
            None,
        )

    reservation = IdempotencyKey(
        organization_id=organization_id,
        endpoint=endpoint[:80],
        key=key,
        request_hash=request_hash_value,
        response_status=0,
        response_body=None,
        expires_at=now + timedelta(hours=settings.idempotency_ttl_hours),
    )
    db.add(reservation)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = _find(db, organization_id, endpoint, key)
        if existing is None:  # pragma: no cover - unique violation without row
            raise ConflictError(
                "This Idempotency-Key could not be reserved; retry with a new key."
            ) from None
        if existing.request_hash != request_hash_value:
            raise ConflictError(
                "This Idempotency-Key was already used with a different request."
            ) from None
        if existing.response_status == 0:
            raise ConflictError(
                "A request with this Idempotency-Key is still in progress."
            ) from None
        return (
            Replay(
                status_code=existing.response_status,
                body=dict(existing.response_body or {}),
            ),
            None,
        )

    db.refresh(reservation)
    return None, reservation


def complete(
    db: Session,
    reservation: IdempotencyKey,
    *,
    status_code: int,
    body: Mapping[str, Any],
) -> None:
    reservation.response_status = status_code
    reservation.response_body = dict(body)
    db.commit()


def abort(db: Session, reservation: IdempotencyKey) -> None:
    """Release an unfinished reservation if the operation failed."""

    current = db.get(IdempotencyKey, reservation.id)
    if current is not None and current.response_status == 0:
        db.delete(current)
        db.commit()


__all__ = [
    "Replay",
    "abort",
    "begin",
    "complete",
    "normalise_key",
    "request_hash",
]
