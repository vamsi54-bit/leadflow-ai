"""Database health checks and explicit schema initialisation."""

from __future__ import annotations

import logging
from collections.abc import Iterator

from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.errors import DatabaseUnavailableError
from app.database.base import Base
from app.database.session import build_engine, build_session_factory

logger = logging.getLogger(__name__)


def verify_database_connection(session_factory: sessionmaker[Session]) -> None:
    """Execute ``SELECT 1`` and translate any failure into a 503 domain error."""

    try:
        with session_factory() as session:
            session.execute(text("SELECT 1"))
    except Exception as exc:  # readiness must never leak a stack trace to a client
        logger.error("Database readiness check failed: %s", type(exc).__name__)
        raise DatabaseUnavailableError() from exc


def missing_tables(engine: Engine) -> set[str]:
    """Return schema tables that have not been created yet."""

    existing = set(inspect(engine).get_table_names())
    return set(Base.metadata.tables) - existing


def create_schema(engine: Engine) -> None:
    """Development/test helper.

    Production uses ``alembic upgrade head``; this function exists so tests and
    a first local run can create the schema explicitly without the app doing it
    implicitly at import time.
    """

    import app.models  # noqa: F401  (populate metadata)

    Base.metadata.create_all(bind=engine)


def drop_schema(engine: Engine) -> None:
    import app.models  # noqa: F401

    Base.metadata.drop_all(bind=engine)


def _expected_tables() -> Iterator[str]:
    import app.models  # noqa: F401

    yield from sorted(Base.metadata.tables)


def main() -> None:
    settings = get_settings()
    engine = build_engine(settings)
    try:
        create_schema(engine)
        tables = ", ".join(_expected_tables())
        print(f"Initialised {settings.redacted_database_url}")
        print(f"Tables: {tables}")
        print("For real environments use: alembic upgrade head")
    except SQLAlchemyError as exc:
        raise SystemExit(f"Could not initialise the database: {exc}") from exc
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()


__all__ = [
    "build_engine",
    "build_session_factory",
    "create_schema",
    "drop_schema",
    "missing_tables",
    "verify_database_connection",
]
