"""Dashboard response contracts.

The period is expressed in the organization's local timezone. ``from`` is a
Python keyword, so the internal attribute is ``from_`` with the public alias
``from``.
"""

from __future__ import annotations

from datetime import date

from pydantic import Field

from app.models.enums import LeadSource
from app.schemas.common import BaseSchema


class DashboardPeriod(BaseSchema):
    from_: date = Field(alias="from")
    to: date
    days: int = Field(ge=1, le=366)
    timezone: str


class DashboardSummary(BaseSchema):
    total_leads: int = Field(ge=0)
    new_leads: int = Field(ge=0)
    follow_ups_due: int = Field(ge=0)
    follow_ups_overdue: int = Field(ge=0)
    converted_leads: int = Field(ge=0)
    conversion_rate: float = Field(ge=0, le=100)
    period: DashboardPeriod


class TrendPoint(BaseSchema):
    date: date
    created: int = Field(ge=0)
    converted: int = Field(ge=0)


class TrendsResponse(BaseSchema):
    points: list[TrendPoint] = Field(default_factory=list)


class SourcePoint(BaseSchema):
    source: LeadSource
    count: int = Field(ge=0)
    percent: float = Field(ge=0, le=100)


class SourcesResponse(BaseSchema):
    items: list[SourcePoint] = Field(default_factory=list)


__all__ = [
    "DashboardPeriod",
    "DashboardSummary",
    "SourcePoint",
    "SourcesResponse",
    "TrendPoint",
    "TrendsResponse",
]
