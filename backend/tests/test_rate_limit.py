"""Sliding-window rate limiter."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from threading import Barrier

import pytest
from sqlalchemy import func, select

from app.core.rate_limit import RateLimiter, RateLimitRule
from app.database.types import utcnow
from app.models.rate_limit import RateLimitEvent
from tests.conftest import DatabaseHarness


@dataclass
class FakeClock:
    now: datetime = field(default_factory=utcnow)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: float) -> None:
        self.now += timedelta(**kwargs)


def test_requests_are_allowed_up_to_the_limit(db: DatabaseHarness) -> None:
    clock = FakeClock()
    limiter = RateLimiter(db.session_factory, clock=clock)

    decisions = [
        limiter.consume("enquiry:abc", limit=3, window=timedelta(hours=1))
        for _ in range(3)
    ]

    assert [decision.allowed for decision in decisions] == [True, True, True]
    assert [decision.remaining for decision in decisions] == [2, 1, 0]


def test_requests_are_blocked_after_the_limit(db: DatabaseHarness) -> None:
    clock = FakeClock()
    limiter = RateLimiter(db.session_factory, clock=clock)
    for _ in range(3):
        limiter.consume("enquiry:abc", limit=3, window=timedelta(hours=1))

    blocked = limiter.consume("enquiry:abc", limit=3, window=timedelta(hours=1))

    assert blocked.allowed is False
    assert blocked.remaining == 0
    assert blocked.retry_after == 3600
    headers = blocked.as_headers()
    assert headers["Retry-After"] == "3600"
    assert headers["X-RateLimit-Limit"] == "3"
    assert headers["X-RateLimit-Remaining"] == "0"


def test_window_slides(db: DatabaseHarness) -> None:
    clock = FakeClock()
    limiter = RateLimiter(db.session_factory, clock=clock)
    for _ in range(2):
        limiter.consume("enquiry:abc", limit=2, window=timedelta(hours=1))

    assert not limiter.consume("enquiry:abc", limit=2, window=timedelta(hours=1)).allowed

    clock.advance(minutes=61)

    assert limiter.consume("enquiry:abc", limit=2, window=timedelta(hours=1)).allowed


def test_buckets_are_independent(db: DatabaseHarness) -> None:
    clock = FakeClock()
    limiter = RateLimiter(db.session_factory, clock=clock)
    limiter.consume("enquiry:first", limit=1, window=timedelta(hours=1))
    limiter.consume("login:first", limit=1, window=timedelta(hours=1))

    assert not limiter.consume(
        "enquiry:first", limit=1, window=timedelta(hours=1)
    ).allowed
    assert not limiter.consume("login:first", limit=1, window=timedelta(hours=1)).allowed
    assert limiter.consume(
        "enquiry:second", limit=1, window=timedelta(hours=1)
    ).allowed


def test_consume_many_is_all_or_nothing(db: DatabaseHarness) -> None:
    clock = FakeClock()
    limiter = RateLimiter(db.session_factory, clock=clock)
    window = timedelta(days=1)
    limiter.consume("workspace:full", limit=1, window=window)

    denied = limiter.consume_many(
        [
            RateLimitRule("user:new", limit=5, window=window),
            RateLimitRule("workspace:full", limit=1, window=window),
        ]
    )

    assert denied.allowed is False
    assert denied.limit == 1
    with db.session_factory() as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(RateLimitEvent)
                .where(RateLimitEvent.bucket == "user:new")
            )
            == 0
        )


def test_concurrent_consumers_never_exceed_the_limit(
    db: DatabaseHarness,
) -> None:
    limiter = RateLimiter(db.session_factory, clock=FakeClock())
    window = timedelta(hours=1)
    workers = 20
    barrier = Barrier(workers)

    def attempt(_: int) -> bool:
        barrier.wait(timeout=10)
        return limiter.consume("concurrent", limit=5, window=window).allowed

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(attempt, range(workers)))

    assert sum(results) == 5
    with db.session_factory() as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(RateLimitEvent)
                .where(RateLimitEvent.bucket == "concurrent")
            )
            == 5
        )


def test_concurrent_batches_share_the_global_limit(
    db: DatabaseHarness,
) -> None:
    limiter = RateLimiter(db.session_factory, clock=FakeClock())
    window = timedelta(days=1)
    workers = 12
    barrier = Barrier(workers)

    def attempt(index: int) -> bool:
        barrier.wait(timeout=10)
        return limiter.consume_many(
            [
                RateLimitRule(
                    bucket=f"ai:user:{index % 3}", limit=10, window=window
                ),
                RateLimitRule(
                    bucket=f"ai:workspace:{index % 3}", limit=10, window=window
                ),
                RateLimitRule(bucket="ai:global", limit=4, window=window),
            ]
        ).allowed

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(attempt, range(workers)))

    assert sum(results) == 4
    with db.session_factory() as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(RateLimitEvent)
                .where(RateLimitEvent.bucket == "ai:global")
            )
            == 4
        )
        # Denied attempts must not charge any of their other buckets.
        assert (
            session.scalar(
                select(func.count())
                .select_from(RateLimitEvent)
                .where(RateLimitEvent.bucket.like("ai:user:%"))
            )
            == 4
        )


def test_prune_removes_only_old_events(db: DatabaseHarness) -> None:
    clock = FakeClock()
    limiter = RateLimiter(db.session_factory, clock=clock)
    limiter.consume("enquiry:old", limit=1, window=timedelta(hours=1))

    clock.advance(hours=25)
    limiter.consume("enquiry:new", limit=1, window=timedelta(hours=1))

    removed = limiter.prune(older_than=timedelta(hours=24))

    assert removed == 1
    assert limiter.consume("enquiry:new", limit=1, window=timedelta(hours=1)).allowed is (
        False
    )


def test_identifier_hashing_is_stable_and_short() -> None:
    first = RateLimiter.hash_identifier(" Owner@Example.com ")
    second = RateLimiter.hash_identifier("owner@example.com")

    assert first == second
    assert len(first) == 32
    assert "owner" not in first


def test_invalid_limit_and_window_are_rejected(db: DatabaseHarness) -> None:
    limiter = RateLimiter(db.session_factory)

    with pytest.raises(ValueError, match="limit"):
        limiter.consume("bucket", limit=0, window=timedelta(hours=1))

    with pytest.raises(ValueError, match="window"):
        limiter.consume("bucket", limit=1, window=timedelta(0))
