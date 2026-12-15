"""User identity within a workspace."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, String, Uuid, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.types import UTCDateTime, enum_check
from app.models.enums import UserRole
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.activity import Activity
    from app.models.ai import AISuggestion
    from app.models.auth import PasswordResetToken, UserSession
    from app.models.follow_up import FollowUp
    from app.models.lead import Lead
    from app.models.note import LeadNote
    from app.models.organization import Organization


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        enum_check("role", UserRole, name="role"),
    )

    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        String(20), nullable=False, default=UserRole.OWNER.value,
        server_default=UserRole.OWNER.value,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)

    organization: Mapped[Organization] = relationship(back_populates="users")
    sessions: Mapped[list[UserSession]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    password_reset_tokens: Mapped[list[PasswordResetToken]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    owned_leads: Mapped[list[Lead]] = relationship(
        back_populates="owner", foreign_keys="Lead.owner_id"
    )
    authored_notes: Mapped[list[LeadNote]] = relationship(
        back_populates="author", foreign_keys="LeadNote.author_id"
    )
    assigned_follow_ups: Mapped[list[FollowUp]] = relationship(
        back_populates="assignee", foreign_keys="FollowUp.assigned_to"
    )
    created_follow_ups: Mapped[list[FollowUp]] = relationship(
        back_populates="creator", foreign_keys="FollowUp.created_by"
    )
    activities: Mapped[list[Activity]] = relationship(
        back_populates="actor_user", foreign_keys="Activity.actor_user_id"
    )
    ai_suggestions: Mapped[list[AISuggestion]] = relationship(
        back_populates="creator", foreign_keys="AISuggestion.created_by"
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r}>"
