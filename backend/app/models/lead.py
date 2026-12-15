"""Lead: the core pipeline entity."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.types import UTCDateTime, enum_check, utcnow
from app.models.enums import ContactMethod, LeadPriority, LeadSource, LeadStatus
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.activity import Activity
    from app.models.ai import AISuggestion
    from app.models.follow_up import FollowUp
    from app.models.note import LeadNote
    from app.models.notification import Notification
    from app.models.organization import Organization
    from app.models.user import User


class Lead(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "leads"
    __table_args__ = (
        CheckConstraint("email IS NOT NULL OR phone IS NOT NULL", name="contact_present"),
        enum_check("status", LeadStatus, name="status"),
        enum_check("priority", LeadPriority, name="priority"),
        enum_check("source", LeadSource, name="source"),
        CheckConstraint(
            "preferred_contact_method IS NULL OR preferred_contact_method IN "
            f"({', '.join(repr(v.value) for v in ContactMethod)})",
            name="preferred_contact_method",
        ),
        CheckConstraint("enquiry_count >= 1", name="enquiry_count_positive"),
        Index("ix_leads_org_created", "organization_id", "created_at"),
        Index("ix_leads_org_status", "organization_id", "status"),
        Index("ix_leads_org_priority", "organization_id", "priority"),
        Index("ix_leads_org_source", "organization_id", "source"),
        Index("ix_leads_org_owner", "organization_id", "owner_id"),
        Index("ix_leads_org_email", "organization_id", "email"),
        Index("ix_leads_org_phone", "organization_id", "phone"),
        Index("ix_leads_org_last_activity", "organization_id", "last_activity_at"),
        Index("ix_leads_org_deleted", "organization_id", "deleted_at"),
    )

    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str | None] = mapped_column(String(254), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    course_interest: Mapped[str | None] = mapped_column(String(120), nullable=True)
    preferred_contact_method: Mapped[str | None] = mapped_column(String(16), nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(
        String(20), nullable=False, default=LeadSource.WEBSITE_FORM.value,
        server_default=LeadSource.WEBSITE_FORM.value,
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=LeadStatus.NEW.value,
        server_default=LeadStatus.NEW.value,
    )
    priority: Mapped[str] = mapped_column(
        String(10), nullable=False, default=LeadPriority.MEDIUM.value,
        server_default=LeadPriority.MEDIUM.value,
    )
    owner_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    enquiry_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    last_contacted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_activity_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utcnow, server_default=text("CURRENT_TIMESTAMP")
    )
    converted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)

    organization: Mapped[Organization] = relationship(back_populates="leads")
    owner: Mapped[User | None] = relationship(
        back_populates="owned_leads", foreign_keys=[owner_id]
    )
    notes: Mapped[list[LeadNote]] = relationship(
        back_populates="lead", cascade="all, delete-orphan", passive_deletes=True
    )
    follow_ups: Mapped[list[FollowUp]] = relationship(
        back_populates="lead", cascade="all, delete-orphan", passive_deletes=True
    )
    activities: Mapped[list[Activity]] = relationship(
        back_populates="lead", passive_deletes=True
    )
    ai_suggestions: Mapped[list[AISuggestion]] = relationship(
        back_populates="lead", cascade="all, delete-orphan", passive_deletes=True
    )
    notifications: Mapped[list[Notification]] = relationship(
        back_populates="lead", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<Lead id={self.id} name={self.name!r} status={self.status!r}>"
