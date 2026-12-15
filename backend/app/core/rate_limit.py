"""Database-backed sliding-window rate limiting.

The API does not consume this yet (Phase 5 adds login and public-form limits),
but the primitive and its clock injection are tested now so later phases build
on a known-good foundation rather than an untested helper.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.database.types import utcnow
from app.models.rate_limit import RateLimitEvent


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    limit: int
    remaining: int
    reset_at: datetime
    retry_after: int

    def as_headers(self) -> dict[str, str]:
        headers = {
            "X-RateLimit-Limit": str(self.limit),
            "X-RateLimit-Remaining": str(max(0, self.remaining)),
            "X-RateLimit-Reset": self.reset_at.isoformat().replace("+00:00", "Z"),
        }
        if not self.allowed:
            headers["Retry-After"] = str(max(1, self.retry_after))
        return headers


class RateLimiter:
    """A sliding window that records one event per allowed request."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        *,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self._session_factory = session_factory
        self._clock = clock

    @staticmethod
    def hash_identifier(value: str) -> str:
        """Hash an email/IP before it becomes part of a bucket key."""

        return hashlib.sha256(value.strip().lower().encode("utf-8")).hexdigest()[:32]

    def consume(
        self,
        bucket: str,
        *,
        limit: int,
        window: timedelta,
    ) -> RateLimitDecision:
        if limit < 1:
            raise ValueError("limit must be at least 1")
        if window <= timedelta(0):
            raise ValueError("window must be positive")

        now = self._clock()
        cutoff = now - window
        reset_at = now + window

        with self._session_factory() as session:
            used = session.scalar(
                select(func.count())
                .select_from(RateLimitEvent)
                .where(
                    RateLimitEvent.bucket == bucket,
                    RateLimitEvent.created_at > cutoff,
                )
            )
            used = int(used or 0)

            if used >= limit:
                return RateLimitDecision(
                    allowed=False,
                    limit=limit,
                    remaining=0,
                    reset_at=reset_at,
                    retry_after=int(window.total_seconds()),
                )

            session.add(RateLimitEvent(bucket=bucket, created_at=now))
            session.commit()

        return RateLimitDecision(
            allowed=True,
            limit=limit,
            remaining=max(0, limit - used - 1),
            reset_at=reset_at,
            retry_after=0,
        )

    def prune(self, *, older_than: timedelta = timedelta(hours=24)) -> int:
        cutoff = self._clock() - older_than
        with self._session_factory() as session:
            result = session.execute(
                delete(RateLimitEvent).where(RateLimitEvent.created_at < cutoff)
            )
            session.commit()
            return int(result.rowcount or 0)
