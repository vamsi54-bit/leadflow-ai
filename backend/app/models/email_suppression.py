"""Email suppression list.

A suppression row stops all automated delivery to an address, either for one
workspace or globally. Public forms can therefore never turn a leaked or
abused address into an unlimited stream of acknowledgements.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import ForeignKey, Index, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.types import UTCDateTime, utcnow
from app.models.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.organization import Organization


class EmailSuppression(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "email_suppressions"
    __table_args__ = (
        # PostgreSQL and SQLite both support partial unique indexes. NULL
        # organization_id means "global"; a non-NULL value scopes the entry to
        # one workspace.
        Index(
            "uq_email_suppressions_org_email",
            "organization_id",
            "email",
            unique=True,
            sqlite_where=text("organization_id IS NOT NULL"),
            postgresql_where=text("organization_id IS NOT NULL"),
        ),
        Index(
            "uq_email_suppressions_global_email",
            "email",
            unique=True,
            sqlite_where=text("organization_id IS NULL"),
            postgresql_where=text("organization_id IS NULL"),
        ),
        Index("ix_email_suppressions_created", "created_at"),
    )

    organization_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=True,
    )
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    reason: Mapped[str] = mapped_column(
        String(40), nullable=False, default="manual", server_default="manual"
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        nullable=False,
        default=utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    organization: Mapped[Organization | None] = relationship()


__all__ = ["EmailSuppression"]
