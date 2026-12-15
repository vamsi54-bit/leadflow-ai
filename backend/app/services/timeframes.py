"""Small timezone and bucket helpers shared by dashboard and analytics.

Dates in the API are local calendar dates in the organization's timezone; the
database stores aware UTC instants. These helpers are the only place that
conversion happens.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.errors import BadRequestError


def org_zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def date_bounds(
    from_: date, to: date, zone: ZoneInfo
) -> tuple[datetime, datetime]:
    """Return the inclusive-start/exclusive-end UTC bounds for local dates."""

    if from_ > to:
        raise BadRequestError("'from' must be on or before 'to'.")
    start = datetime.combine(from_, time.min, tzinfo=zone).astimezone(UTC)
    end = datetime.combine(to + timedelta(days=1), time.min, tzinfo=zone).astimezone(UTC)
    return start, end


def local_date(value: datetime, zone: ZoneInfo) -> date:
    return value.astimezone(zone).date()


def percent(part: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return round(part / total * 100, 1)


def bucket_start(value: date, interval: str) -> date:
    if interval == "week":
        return value - timedelta(days=value.weekday())
    if interval == "month":
        return value.replace(day=1)
    return value


def _next_month(value: date) -> date:
    if value.month == 12:
        return date(value.year + 1, 1, 1)
    return date(value.year, value.month + 1, 1)


def bucket_starts(from_: date, to: date, interval: str) -> list[date]:
    """Zero-filled bucket starts covering ``[from_, to]``."""

    starts: list[date] = []
    current = bucket_start(from_, interval)
    while current <= to:
        starts.append(current)
        if interval == "week":
            current = current + timedelta(days=7)
        elif interval == "month":
            current = _next_month(current)
        else:
            current = current + timedelta(days=1)
    return starts


def assert_bucket_limit(starts: list[date], *, maximum: int = 366) -> None:
    if len(starts) > maximum:
        raise BadRequestError(
            f"The selected range produces more than {maximum} buckets. Choose a shorter range."
        )


__all__ = [
    "assert_bucket_limit",
    "bucket_start",
    "bucket_starts",
    "date_bounds",
    "local_date",
    "org_zone",
    "percent",
]
