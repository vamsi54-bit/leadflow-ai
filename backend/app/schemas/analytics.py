"""Analytics response contracts.

Every figure is computed from persisted leads and follow-ups. The metric
definitions are documented in ``docs/API_SPECIFICATION.md`` §3.11.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import Field

from app.schemas.common import BaseSchema

Interval = Literal["day", "week", "month"]
BreakdownDimension = Literal["status", "source", "course"]


class AnalyticsPeriod(BaseSchema):
    from_: date = Field(alias="from")
    to: date
    timezone: str


class AnalyticsOverview(BaseSchema):
    period: AnalyticsPeriod
    total_leads: int = Field(ge=0)
    enquiries_in_period: int = Field(ge=0)
    converted_in_period: int = Field(ge=0)
    conversion_rate_all_time: float = Field(ge=0, le=100)
    cohort_conversion_rate: float = Field(ge=0, le=100)
    follow_up_completion_rate: float = Field(ge=0, le=100)
    avg_time_to_first_follow_up_hours: float | None = None


class TimeseriesPoint(BaseSchema):
    bucket_start: date
    created: int = Field(ge=0)
    converted: int = Field(ge=0)


class TimeseriesResponse(BaseSchema):
    interval: Interval
    points: list[TimeseriesPoint] = Field(default_factory=list)


class BreakdownItem(BaseSchema):
    key: str
    label: str
    count: int = Field(ge=0)
    percent: float = Field(ge=0, le=100)


class BreakdownResponse(BaseSchema):
    dimension: BreakdownDimension
    items: list[BreakdownItem] = Field(default_factory=list)


class FollowUpPoint(BaseSchema):
    bucket_start: date
    completed: int = Field(ge=0)
    overdue: int = Field(ge=0)


class FollowUpAnalytics(BaseSchema):
    completed: int = Field(ge=0)
    cancelled: int = Field(ge=0)
    overdue_open: int = Field(ge=0)
    pending_open: int = Field(ge=0)
    completion_rate: float = Field(ge=0, le=100)
    points: list[FollowUpPoint] = Field(default_factory=list)


__all__ = [
    "AnalyticsOverview",
    "AnalyticsPeriod",
    "BreakdownDimension",
    "BreakdownItem",
    "BreakdownResponse",
    "FollowUpAnalytics",
    "FollowUpPoint",
    "Interval",
    "TimeseriesPoint",
    "TimeseriesResponse",
]
