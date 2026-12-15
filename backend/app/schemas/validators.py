"""Shared schema helpers and validation rules."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
PHONE_PATTERN = re.compile(r"^[+\d][\d\s()-]{6,19}$")
TIMEZONE_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_+\-]*(?:/[A-Za-z0-9_+\-]+)*$")


def blank_to_none(value: object) -> object:
    if isinstance(value, str) and not value.strip():
        return None
    return value


def normalise_email(value: object) -> object:
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip().lower()
    return value


def normalise_optional_text(value: object) -> object:
    if value is None:
        return None
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


def normalise_phone(value: object) -> object:
    """Strip formatting and keep a leading ``+`` plus digits only."""

    if value is None:
        return None
    if not isinstance(value, str):
        return value
    stripped = value.strip()
    if not stripped:
        return None
    cleaned = re.sub(r"[\s().-]", "", stripped)
    if not cleaned:
        return None
    prefix = "+" if cleaned.startswith("+") else ""
    digits = cleaned[1:] if prefix else cleaned
    if not digits.isdigit() or not 7 <= len(digits) <= 15:
        raise ValueError("Enter a valid phone number with 7 to 15 digits.")
    return f"{prefix}{digits}"


def validate_password(value: str) -> str:
    if not 10 <= len(value) <= 128:
        raise ValueError("Password must be between 10 and 128 characters.")
    if not any(character.isalpha() for character in value):
        raise ValueError("Password must contain at least one letter.")
    if not any(character.isdigit() for character in value):
        raise ValueError("Password must contain at least one digit.")
    return value


def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def validate_timezone(value: str | None) -> str | None:
    if value is None:
        return None
    timezone = value.strip()
    if not TIMEZONE_PATTERN.fullmatch(timezone):
        raise ValueError("Use an IANA timezone name, for example Asia/Kolkata.")
    try:
        ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Use a valid IANA timezone name, for example Asia/Kolkata.") from exc
    return timezone
