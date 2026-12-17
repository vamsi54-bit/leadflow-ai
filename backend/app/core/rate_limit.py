"""Database-backed sliding-window rate limiting.

Buckets are counted and recorded in one locked transaction so concurrent
requests cannot both consume the last free slot. Single-bucket callers use
``consume``; AI generation uses ``consume_many`` to enforce user, workspace and
global limits atomically (all three or none).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.database.types import utcnow
from app.models.rate_limit import RateLimitEvent


@dataclass(frozen=True)
class RateLimitRule:
    """One bucket to consume in a batch."""

    bucket: str
    limit: int
    window: timedelta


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
        return self.consume_many(
            [RateLimitRule(bucket=bucket, limit=limit, window=window)]
        )

    def consume_many(self, rules: Sequence[RateLimitRule]) -> RateLimitDecision:
        """Atomically consume all rules, or none of them.

        Counting and inserting happen under a database lock so two concurrent
        requests cannot both observe the last free slot. PostgreSQL uses a
        transaction-scoped advisory lock; SQLite starts an immediate
        transaction so its single writer is acquired before the count. The
        rules are checked in a deterministic bucket order to avoid deadlocks
        when batches overlap.
        """

        ordered = self._validated(rules)
        with self._session_factory() as session:
            decision = self._consume_locked(session, ordered)
            if decision.allowed:
                session.commit()
            else:
                # No rows were inserted for a rejected batch. Roll back so the
                # advisory lock is released immediately.
                session.rollback()
            return decision

    def consume_many_in_session(
        self, session: Session, rules: Sequence[RateLimitRule]
    ) -> RateLimitDecision:
        """Consume rules inside the caller's transaction.

        The caller owns commit/rollback. This is used by the automation engine
        so an email send, its notification row and its quota events can share
        one transaction, and by HTTP handlers that already hold a session.
        """

        ordered = self._validated(rules)
        return self._consume_locked(session, ordered)

    def _validated(
        self, rules: Sequence[RateLimitRule]
    ) -> list[RateLimitRule]:
        ordered = sorted(rules, key=lambda rule: rule.bucket)
        if not ordered:
            raise ValueError("at least one rule is required")
        for rule in ordered:
            if rule.limit < 1:
                raise ValueError("limit must be at least 1")
            if rule.window <= timedelta(0):
                raise ValueError("window must be positive")
        return ordered

    def _consume_locked(
        self, session: Session, ordered: Sequence[RateLimitRule]
    ) -> RateLimitDecision:
        now = self._clock()
        self._acquire_write_lock(session, ordered)

        decisions: list[RateLimitDecision] = []
        for rule in ordered:
            used = session.scalar(
                select(func.count())
                .select_from(RateLimitEvent)
                .where(
                    RateLimitEvent.bucket == rule.bucket,
                    RateLimitEvent.created_at > now - rule.window,
                )
            )
            used = int(used or 0)
            if used >= rule.limit:
                # Nothing has been inserted yet. The caller rolls back, which
                # also releases the lock, without consuming the other buckets.
                return RateLimitDecision(
                    allowed=False,
                    limit=rule.limit,
                    remaining=0,
                    reset_at=now + rule.window,
                    retry_after=int(rule.window.total_seconds()),
                )
            decisions.append(
                RateLimitDecision(
                    allowed=True,
                    limit=rule.limit,
                    remaining=max(0, rule.limit - used - 1),
                    reset_at=now + rule.window,
                    retry_after=0,
                )
            )

        session.add_all(
            RateLimitEvent(bucket=rule.bucket, created_at=now)
            for rule in ordered
        )
        session.flush()
        return min(decisions, key=lambda decision: decision.remaining)

    @staticmethod
    def _acquire_write_lock(
        session: Session, rules: Sequence[RateLimitRule]
    ) -> None:
        dialect = session.get_bind().dialect.name
        if dialect == "postgresql":
            for bucket in sorted({rule.bucket for rule in rules}):
                session.execute(
                    text(
                        "SELECT pg_advisory_xact_lock("
                        "CAST(:key AS bigint))"
                    ),
                    {"key": _advisory_lock_key(bucket)},
                )
        elif dialect == "sqlite":
            # pysqlite defers BEGIN until the first write; issuing it now takes
            # SQLite's write lock before the count, closing the same race.
            session.execute(text("BEGIN IMMEDIATE"))

    def prune(self, *, older_than: timedelta = timedelta(hours=24)) -> int:
        cutoff = self._clock() - older_than
        with self._session_factory() as session:
            result = session.execute(
                delete(RateLimitEvent).where(RateLimitEvent.created_at < cutoff)
            )
            session.commit()
            return int(result.rowcount or 0)


def _advisory_lock_key(bucket: str) -> int:
    """Map a bucket to a stable signed 64-bit PostgreSQL advisory-lock key."""

    digest = hashlib.sha256(bucket.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big", signed=True)
