"""Sliding-window rate limiter."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

import pytest

from app.core.rate_limit import RateLimiter
from app.database.types import utcnow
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
