"""Query-string parsing helpers shared by list endpoints."""

from __future__ import annotations

from collections.abc import Iterable

from app.core.errors import UnsupportedFilterError


def parse_csv(
    raw: str | None, allowed: Iterable[str], *, field: str
) -> list[str] | None:
    """Parse ``a,b,c`` and reject any value outside the documented enum."""

    if raw is None:
        return None
    values = [part.strip() for part in raw.split(",") if part.strip()]
    if not values:
        raise UnsupportedFilterError(f"Unknown {field} value.")
    allowed_set = set(allowed)
    invalid = [value for value in values if value not in allowed_set]
    if invalid:
        raise UnsupportedFilterError(
            f"Unknown {field} value: {invalid[0]}.", 
            details=[
                {
                    "field": field,
                    "issue": f"Unknown {field} value: {invalid[0]}.",
                    "type": "unsupported_filter",
                }
            ],
        )
    return values


__all__ = ["parse_csv"]
