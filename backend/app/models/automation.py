"""Automation configuration and execution ledger."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
    Uuid,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.types import UTCDateTime, enum_check, utcnow
from app.models.enums import (
    AutomationAction,
    AutomationKey,
    AutomationTrigger,
    RunStatus,
)
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.follow_up import FollowUp
    from app.models.lead import Lead
    from app.models.notification import Notification
    from app.models.organization import Organization


class Automation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "automations"
    __table_args__ = (
        UniqueConstraint("organization_id", "key", name="uq_automations_org_key"),
        enum_check("key", AutomationKey, name="key"),
        enum_check("trigger", AutomationTrigger, name="trigger"),
        enum_check("action_type", AutomationAction, name="action_type"),
        Index(
            "ix_automations_org_trigger_enabled",
            "organization_id",
            "trigger",
            "is_enabled",
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    key: Mapped[str] = mapped_column(String(60), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    trigger: Mapped[str] = mapped_column(String(30), nullable=False)
    action_type: Mapped[str] = mapped_column(String(30), nullable=False)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    organization: Mapped[Organization] = relationship(back_populates="automations")
    runs: Mapped[list[AutomationRun]] = relationship(
        back_populates="automation",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class AutomationRun(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "automation_runs"
    __table_args__ = (
        enum_check("trigger", AutomationTrigger, name="trigger"),
        enum_check("status", RunStatus, name="status"),
        CheckConstraint("attempt_count >= 0 AND attempt_count <= 3", name="attempt_count_range"),
        Index("ix_runs_org_created", "organization_id", "created_at"),
        Index("ix_runs_automation_created", "automation_id", "created_at"),
        Index("ix_runs_status_scheduled", "status", "scheduled_for"),
    )

    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    automation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("automations.id", ondelete="CASCADE"),
        nullable=False,
    )
    lead_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("leads.id", ondelete="SET NULL"), nullable=True
    )
    follow_up_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("follow_ups.id", ondelete="SET NULL"), nullable=True
    )
    trigger: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(
        String(12), nullable=False, default=RunStatus.QUEUED.value,
        server_default=RunStatus.QUEUED.value,
    )
    attempt_count: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default=text("0")
    )
    idempotency_key: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True
    )
    scheduled_for: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    skip_reason: Mapped[str | None] = mapped_column(String(60), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utcnow, server_default=text("CURRENT_TIMESTAMP")
    )

    automation: Mapped[Automation] = relationship(back_populates="runs")
    lead: Mapped[Lead | None] = relationship(foreign_keys=[lead_id])
    follow_up: Mapped[FollowUp | None] = relationship(foreign_keys=[follow_up_id])
    notifications: Mapped[list[Notification]] = relationship(
        back_populates="automation_run", passive_deletes=True
    )
