"""Follow-up commitments tied to a lead."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.types import UTCDateTime, enum_check
from app.models.enums import FollowUpStatus
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.lead import Lead
    from app.models.user import User


class FollowUp(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "follow_ups"
    __table_args__ = (
        enum_check("status", FollowUpStatus, name="status"),
        CheckConstraint(
            "status <> 'completed' OR completed_at IS NOT NULL",
            name="completed_requires_timestamp",
        ),
        Index("ix_follow_ups_org_status_due", "organization_id", "status", "due_at"),
        Index("ix_follow_ups_lead_status", "lead_id", "status"),
        Index("ix_follow_ups_assignee_due", "assigned_to", "status", "due_at"),
        # The database-level half of the "one pending follow-up per lead" rule.
        # SQLite and PostgreSQL both support partial indexes.
        Index(
            "uq_follow_ups_pending_lead",
            "lead_id",
            unique=True,
            sqlite_where=text("status = 'pending'"),
            postgresql_where=text("status = 'pending'"),
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    lead_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False
    )
    assigned_to: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=FollowUpStatus.PENDING.value,
        server_default=FollowUpStatus.PENDING.value,
    )
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    lead: Mapped[Lead] = relationship(back_populates="follow_ups")
    assignee: Mapped[User | None] = relationship(
        back_populates="assigned_follow_ups", foreign_keys=[assigned_to]
    )
    creator: Mapped[User | None] = relationship(
        back_populates="created_follow_ups", foreign_keys=[created_by]
    )
