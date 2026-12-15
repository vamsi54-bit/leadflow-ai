"""Stored AI suggestions awaiting a human decision."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import JSON, ForeignKey, Index, Integer, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.types import UTCDateTime, enum_check, utcnow
from app.models.enums import AISuggestionKind, AISuggestionStatus
from app.models.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.lead import Lead
    from app.models.user import User


class AISuggestion(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "ai_suggestions"
    __table_args__ = (
        enum_check("kind", AISuggestionKind, name="kind"),
        enum_check("status", AISuggestionStatus, name="status"),
        Index("ix_ai_lead_kind_created", "lead_id", "kind", "created_at"),
        Index("ix_ai_org_created", "organization_id", "created_at"),
        Index("ix_ai_input_hash", "input_hash"),
    )

    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    lead_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(12), nullable=False, default=AISuggestionStatus.READY.value,
        server_default=AISuggestionStatus.READY.value,
    )
    provider: Mapped[str | None] = mapped_column(String(40), nullable=True)
    model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    created_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    applied_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utcnow, server_default=text("CURRENT_TIMESTAMP")
    )

    lead: Mapped[Lead] = relationship(back_populates="ai_suggestions")
    creator: Mapped[User | None] = relationship(
        back_populates="ai_suggestions", foreign_keys=[created_by]
    )
