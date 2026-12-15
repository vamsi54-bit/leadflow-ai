"""Engine, session, schema and portability behaviour."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.core.errors import DatabaseUnavailableError
from app.database.base import Base
from app.database.initialization import (
    create_schema,
    drop_schema,
    missing_tables,
    verify_database_connection,
)
from app.database.session import build_engine, build_session_factory, session_scope
from app.database.types import UTCDateTime
from app.models import Lead, Organization
from tests.conftest import DatabaseHarness, make_settings


def _organization(slug: str = "verma") -> Organization:
    return Organization(
        name="Verma Academy",
        slug=slug,
        public_form_key=f"form-{slug}",
    )


def test_migrated_database_has_every_model_table(db: DatabaseHarness) -> None:
    tables = set(inspect(db.engine).get_table_names())

    assert set(Base.metadata.tables) <= tables
    assert "alembic_version" in tables


def test_session_round_trip_persists_uuid_primary_key(db: DatabaseHarness) -> None:
    with db.session() as session:
        organization = _organization()
        session.add(organization)
        session.commit()
        organization_id = organization.id

    with db.session() as session:
        loaded = session.get(Organization, organization_id)

    assert isinstance(loaded, Organization)
    assert isinstance(loaded.id, UUID)
    assert loaded.id == organization_id


def test_timestamps_are_timezone_aware_utc_after_reload(db: DatabaseHarness) -> None:
    with db.session() as session:
        organization = _organization()
        session.add(organization)
        session.commit()
        organization_id = organization.id

    with db.session() as session:
        loaded = session.get(Organization, organization_id)
        assert loaded.created_at.tzinfo is not None
        assert loaded.created_at.utcoffset() == timedelta(0)
        assert loaded.updated_at.utcoffset() == timedelta(0)


def test_naive_datetimes_are_stored_as_utc(db: DatabaseHarness) -> None:
    naive = datetime(2026, 1, 15, 9, 30, 0)
    with db.session() as session:
        organization = _organization()
        organization.created_at = naive
        session.add(organization)
        session.commit()
        organization_id = organization.id

    with db.session() as session:
        loaded = session.get(Organization, organization_id)
        assert loaded.created_at == naive.replace(tzinfo=UTC)


def test_datetime_from_a_non_utc_zone_is_converted(db: DatabaseHarness) -> None:
    kolkata = timezone(timedelta(hours=5, minutes=30))
    local = datetime(2026, 1, 15, 9, 30, 0, tzinfo=kolkata)
    with db.session() as session:
        organization = _organization()
        organization.created_at = local
        session.add(organization)
        session.commit()
        organization_id = organization.id

    with db.session() as session:
        loaded = session.get(Organization, organization_id)
        assert loaded.created_at == local.astimezone(UTC)


def test_sqlite_foreign_keys_are_enforced(db: DatabaseHarness) -> None:
    with db.session() as session:
        assert session.scalar(text("PRAGMA foreign_keys")) == 1

        session.add(
            Lead(
                organization_id=uuid4(),
                name="Ghost Lead",
                email="ghost@example.com",
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_session_scope_commits_and_rolls_back(db: DatabaseHarness) -> None:
    with session_scope(db.session_factory) as session:
        session.add(_organization())

    with db.session() as session:
        assert session.scalar(select(func.count()).select_from(Organization)) == 1

    with pytest.raises(RuntimeError), session_scope(db.session_factory) as session:
        session.add(_organization(slug="rolled-back"))
        raise RuntimeError("abort")

    with db.session() as session:
        assert session.scalar(select(func.count()).select_from(Organization)) == 1


def test_create_and_drop_schema_are_explicit(tmp_path) -> None:
    database_path = tmp_path / "fresh.db"
    settings = make_settings(database_url=f"sqlite:///{database_path.as_posix()}")
    engine = build_engine(settings)
    try:
        assert missing_tables(engine) == set(Base.metadata.tables)

        create_schema(engine)
        assert missing_tables(engine) == set()

        drop_schema(engine)
        assert missing_tables(engine) == set(Base.metadata.tables)
    finally:
        engine.dispose()


def test_verify_database_connection_reports_unavailable(tmp_path) -> None:
    # Point SQLite at a directory: it cannot open one, which is the same failure
    # shape as an unreachable production database.
    settings = make_settings(database_url=f"sqlite:///{tmp_path.as_posix()}")
    engine = build_engine(settings)
    factory = build_session_factory(engine)
    try:
        with pytest.raises(DatabaseUnavailableError):
            verify_database_connection(factory)
    finally:
        engine.dispose()


def test_utc_datetime_type_is_cached() -> None:
    first = UTCDateTime()
    second = UTCDateTime()

    # TypeDecorator instances are compared by their Python-side class and impl.
    assert first.cache_ok is True
    assert type(first) is type(second)
