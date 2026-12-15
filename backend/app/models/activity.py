"""Append-only audit trail."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import JSON, ForeignKey, Index, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.types import UTCDateTime, enum_check, utcnow
from app.models.enums import ActivityType, ActorType
from app.models.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.lead import Lead
    from app.models.user import User


class Activity(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "activities"
    __table_args__ = (
        enum_check("actor_type", ActorType, name="actor_type"),
        enum_check("type", ActivityType, name="type"),
        Index("ix_activities_lead_created", "lead_id", "created_at"),
        Index("ix_activities_org_created", "organization_id", "created_at"),
    )

    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    lead_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("leads.id", ondelete="SET NULL"), nullable=True
    )
    actor_type: Mapped[str] = mapped_column(String(12), nullable=False)
    actor_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    type: Mapped[str] = mapped_column(String(40), nullable=False)
    summary: Mapped[str] = mapped_column(String(255), nullable=False)
    # ``metadata`` is reserved on SQLAlchemy declarative classes, so the Python
    # attribute is metadata_ while the database column keeps the documented name.
    metadata_: Mapped[dict[str, Any] | None] = mapped_column(
        "metadata", JSON, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utcnow, server_default=text("CURRENT_TIMESTAMP")
    )

    lead: Mapped[Lead | None] = relationship(
        back_populates="activities", foreign_keys=[lead_id]
    )
    actor_user: Mapped[User | None] = relationship(
        back_populates="activities", foreign_keys=[actor_user_id]
    )
