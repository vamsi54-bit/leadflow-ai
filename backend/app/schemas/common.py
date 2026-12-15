"""Common response envelopes and pagination."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.database.types import utcnow


class BaseSchema(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        str_strip_whitespace=True,
        extra="forbid",
    )


class Page[T](BaseSchema):
    items: list[T]
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)
    total: int = Field(default=0, ge=0)
    total_pages: int = Field(default=0, ge=0)


class ErrorDetail(BaseSchema):
    field: str
    issue: str
    type: str = "value_error"


class ErrorBody(BaseSchema):
    code: str
    message: str
    details: list[ErrorDetail] | None = None
    request_id: str


class ErrorEnvelope(BaseSchema):
    error: ErrorBody


class HealthResponse(BaseSchema):
    status: Literal["ok"] = "ok"
    version: str
    time: datetime = Field(default_factory=utcnow)


class ReadinessResponse(BaseSchema):
    status: Literal["ok"] = "ok"
    database: Literal["ok"] = "ok"


class MessageResponse(BaseSchema):
    message: str


class MetaEnums(BaseSchema):
    lead_status: list[str]
    lead_priority: list[str]
    lead_source: list[str]
    contact_method: list[str]
    course_suggestions: list[str]
    follow_up_status: list[str]


JsonObject = dict[str, Any]
