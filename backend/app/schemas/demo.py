"""Demo workspace reset response."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field

from app.schemas.common import BaseSchema


class DemoResetResult(BaseSchema):
    leads: int = Field(ge=0)
    follow_ups: int = Field(ge=0)
    activities: int = Field(ge=0)
    reset_at: datetime


__all__ = ["DemoResetResult"]
