"""Lead note schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.schemas.common import BaseSchema


class NoteCreate(BaseSchema):
    body: str = Field(min_length=1, max_length=4000)


class NoteUpdate(BaseSchema):
    body: str = Field(min_length=1, max_length=4000)


class NoteRead(BaseSchema):
    id: UUID
    lead_id: UUID
    author_id: UUID | None = None
    author_name: str | None = None
    body: str
    created_at: datetime
    updated_at: datetime
