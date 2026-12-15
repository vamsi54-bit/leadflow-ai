"""Enforce one pending follow-up per lead at the database level.

Revision ID: 0002_pending_follow_up_unique
Revises: 0001_initial_schema
Create Date: 2026-12-11
Note: revision ids must fit alembic_version.version_num (VARCHAR(32)) on PostgreSQL.

"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0002_pending_follow_up_unique"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "uq_follow_ups_pending_lead",
        "follow_ups",
        ["lead_id"],
        unique=True,
        sqlite_where=sa.text("status = 'pending'"),
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_index("uq_follow_ups_pending_lead", table_name="follow_ups")
