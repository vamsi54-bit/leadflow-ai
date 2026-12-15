"""Add the Phase 8 AI suggestion kinds.

Revision ID: 0003_phase8_ai_kinds
Revises: 0002_phase6_pending_follow_up_unique
Create Date: 2026-12-13

"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0003_phase8_ai_kinds"
down_revision: str | None = "0002_pending_follow_up_unique"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_KIND_CHECK = (
    "kind IN ('summary', 'insights', 'reply_draft', 'next_step', "
    "'categorization', 'priority')"
)
_OLD_KIND_CHECK = "kind IN ('categorization', 'summary', 'reply_draft', 'priority')"


def upgrade() -> None:
    with op.batch_alter_table("ai_suggestions", schema=None) as batch_op:
        batch_op.drop_constraint(op.f("ck_ai_suggestions_kind"), type_="check")
        batch_op.create_check_constraint(op.f("ck_ai_suggestions_kind"), _KIND_CHECK)


def downgrade() -> None:
    # The old constraint cannot represent the new kinds, so remove only those
    # rows before restoring it. Legacy kinds are preserved.
    op.execute(
        "DELETE FROM ai_suggestions WHERE kind IN ('insights', 'next_step')"
    )
    with op.batch_alter_table("ai_suggestions", schema=None) as batch_op:
        batch_op.drop_constraint(op.f("ck_ai_suggestions_kind"), type_="check")
        batch_op.create_check_constraint(op.f("ck_ai_suggestions_kind"), _OLD_KIND_CHECK)
