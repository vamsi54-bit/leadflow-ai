"""Database primitives: the declarative base and portable column types."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from enum import Enum
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, TypeDecorator
from sqlalchemy.engine.interfaces import Dialect

# Deterministic constraint names make Alembic diffs readable and prevent
# anonymous constraints that cannot be dropped later.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def utcnow() -> datetime:
    """Return the current instant as an aware UTC datetime."""

    return datetime.now(UTC)


class UTCDateTime(TypeDecorator[datetime]):
    """A timezone-aware datetime that stays correct on SQLite.

    SQLite has no native timestamp type, so SQLAlchemy stores a naive string.
    This type normalises every write to UTC and reattaches UTC on read, which
    keeps the application contract ("always aware UTC") true on both SQLite and
    PostgreSQL.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        value = value.astimezone(UTC)
        if dialect.name == "sqlite":
            return value.replace(tzinfo=None)
        return value

    def process_result_value(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


def enum_values(enum_type: type[Enum]) -> list[str]:
    return [str(member.value) for member in enum_type]


def enum_check(column: str, enum_type: type[Enum], *, name: str) -> CheckConstraint:
    """Build a portable ``column IN ('a', 'b')`` check from a StrEnum."""

    allowed = ", ".join(f"'{value}'" for value in enum_values(enum_type))
    return CheckConstraint(f"{column} IN ({allowed})", name=name)


def quoted_list(values: Iterable[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


def json_safe(value: Any) -> Any:
    """Small helper used by tests and future services to normalise UUIDs/dates."""

    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return value
