"""Engine and session construction.

The app factory owns the engine and stores it on ``app.state``. There is no
module-level global session, which keeps tests isolated and prevents an engine
created for one configuration leaking into another.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.requests import Request

from app.core.config import Settings


def _is_memory_database(database_url: str) -> bool:
    url = make_url(database_url)
    return url.get_backend_name() == "sqlite" and url.database in {None, "", ":memory:"}


def _ensure_sqlite_directory(database_url: str) -> None:
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite" or not url.database:
        return
    if url.database == ":memory:":
        return
    Path(url.database).expanduser().parent.mkdir(parents=True, exist_ok=True)


def _is_neon_pooler(database_url: str) -> bool:
    """Neon's PgBouncer endpoint is named ``...-pooler...``."""

    url = make_url(database_url)
    host = (url.host or "").lower()
    return "-pooler" in host


def build_engine(settings: Settings) -> Engine:
    """Create a SQLAlchemy engine from validated settings.

    SQLite needs ``check_same_thread=False`` because FastAPI runs synchronous
    route handlers in a worker thread. In-memory databases additionally need a
    ``StaticPool`` so every session sees the same database.

    Neon's pooled endpoint runs PgBouncer in transaction mode, which cannot
    carry server-side prepared statements between transactions. psycopg 3
    prepares automatically after a few executions, so the threshold is
    disabled for a ``-pooler`` host (or when the operator sets
    ``DB_DISABLE_PREPARED_STATEMENTS=true``).
    """

    database_url = settings.resolved_database_url
    if settings.is_sqlite:
        _ensure_sqlite_directory(database_url)
        connect_args = {"check_same_thread": False, "timeout": 30}
        engine_kwargs: dict[str, object] = {
            "connect_args": connect_args,
            "pool_pre_ping": True,
        }
        if _is_memory_database(database_url):
            engine_kwargs["poolclass"] = StaticPool
        engine = create_engine(database_url, **engine_kwargs)

        @event.listens_for(engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine

    connect_args: dict[str, object] = {}
    if (
        settings.db_disable_prepared_statements
        or _is_neon_pooler(database_url)
    ):
        # psycopg 3 accepts ``None`` to prepare nothing at all.
        connect_args["prepare_threshold"] = None
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_recycle=1800,
        connect_args=connect_args,
    )


def build_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(
        bind=engine,
        class_=Session,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


def get_db(request: Request) -> Iterator[Session]:
    """FastAPI dependency: yield a session and always close it."""

    session_factory: sessionmaker[Session] = request.app.state.session_factory
    session = session_factory()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@contextmanager
def session_scope(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    """Commit on success, roll back on failure, always close."""

    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
