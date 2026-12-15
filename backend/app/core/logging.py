"""Structured application logging.

Standard-library logging only: one line per event with a request id, UTC
timestamps and no dependency that would need installing on Windows.
"""

from __future__ import annotations

import logging
import time
from contextvars import ContextVar
from uuid import uuid4

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


def new_request_id() -> str:
    return str(uuid4())


def get_request_id() -> str:
    return request_id_var.get()


class RequestIdFilter(logging.Filter):
    """Attach the current request id to every record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


class UTCFormatter(logging.Formatter):
    """Render timestamps in UTC, independent of the machine timezone."""

    converter = time.gmtime


def configure_logging(level: str = "INFO") -> None:
    """Configure root logging once per process."""

    handler = logging.StreamHandler()
    handler.setFormatter(
        UTCFormatter(
            "%(asctime)s %(levelname)s %(name)s %(message)s request_id=%(request_id)s",
            datefmt="%Y-%m-%dT%H:%M:%SZ",
        )
    )
    handler.addFilter(RequestIdFilter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())

    # Uvicorn installs its own handlers; let them use the same level and avoid
    # duplicate lines by not propagating access logs through the root logger.
    for name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = True
    logging.getLogger("uvicorn.access").propagate = False
