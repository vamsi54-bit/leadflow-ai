"""The Alembic migration must create, drop and recreate the documented schema."""

from __future__ import annotations

from pathlib import Path

from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import Engine

from alembic import command
from app.database.base import Base
from tests.conftest import alembic_config

DOCUMENTED_TABLES = {
    "organizations",
    "users",
    "sessions",
    "password_reset_tokens",
    "leads",
    "lead_notes",
    "follow_ups",
    "activities",
    "automations",
    "automation_runs",
    "notifications",
    "ai_suggestions",
    "rate_limit_events",
    "email_suppressions",
    "idempotency_keys",
}


def _engine(path: Path) -> Engine:
    return create_engine(f"sqlite:///{path.as_posix()}")


def test_migration_round_trip(tmp_path: Path) -> None:
    database_path = tmp_path / "migration.db"
    url = f"sqlite:///{database_path.as_posix()}"
    config = alembic_config(url)

    command.upgrade(config, "head")

    engine = _engine(database_path)
    try:
        tables = set(inspect(engine).get_table_names())
        assert tables == DOCUMENTED_TABLES | {"alembic_version"}
        assert set(Base.metadata.tables) == DOCUMENTED_TABLES
    finally:
        engine.dispose()

    command.downgrade(config, "base")
    engine = _engine(database_path)
    try:
        assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    finally:
        engine.dispose()

    command.upgrade(config, "head")
    engine = _engine(database_path)
    try:
        assert set(inspect(engine).get_table_names()) >= DOCUMENTED_TABLES
    finally:
        engine.dispose()


def test_revision_ids_fit_the_alembic_version_column(tmp_path: Path) -> None:
    """PostgreSQL strictly enforces alembic_version.version_num VARCHAR(32)."""

    script = ScriptDirectory.from_config(
        alembic_config(f"sqlite:///{(tmp_path / 'ids.db').as_posix()}")
    )

    revisions = list(script.walk_revisions())
    assert revisions
    assert all(len(revision.revision) <= 32 for revision in revisions)


def test_migration_matches_orm_columns(tmp_path: Path) -> None:
    database_path = tmp_path / "columns.db"
    config = alembic_config(f"sqlite:///{database_path.as_posix()}")
    command.upgrade(config, "head")

    engine = _engine(database_path)
    try:
        inspector = inspect(engine)
        for table_name, table in Base.metadata.tables.items():
            migrated_columns = {column["name"] for column in inspector.get_columns(table_name)}
            model_columns = {column.name for column in table.columns}
            assert migrated_columns == model_columns, table_name
    finally:
        engine.dispose()
