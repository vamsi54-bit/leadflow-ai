"""AI suggestion and status schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field

from app.models.enums import AISuggestionKind, AISuggestionStatus
from app.schemas.common import BaseSchema
from app.schemas.lead import LeadRead

AI_DISCLAIMER = (
    "AI-generated suggestion. Review before acting. Nothing is sent or "
    "changed automatically."
)


class AISuggestionRead(BaseSchema):
    id: UUID
    lead_id: UUID
    lead_name: str | None = None
    kind: AISuggestionKind
    status: AISuggestionStatus
    provider: str | None = None
    model: str | None = None
    content: dict[str, Any]
    latency_ms: int | None = Field(default=None, ge=0)
    cached: bool = False
    disclaimer: str = AI_DISCLAIMER
    created_at: datetime


class AIStatusRead(BaseSchema):
    enabled: bool
    provider: str | None = None
    model: str | None = None
    reason: str
    features: list[AISuggestionKind] = Field(default_factory=list)


class AISuggestionApplyResult(BaseSchema):
    suggestion: AISuggestionRead
    lead: LeadRead | None = None


class ReplyDraftRequest(BaseSchema):
    """Optional tone for a follow-up message draft."""

    tone: Literal["professional", "friendly", "concise"] = "professional"
