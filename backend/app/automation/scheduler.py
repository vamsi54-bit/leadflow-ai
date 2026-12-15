"""Lightweight in-process scheduler.

One asyncio task ticks every ``SCHEDULER_POLL_SECONDS`` and performs blocking DB
work in the thread pool. It is deliberately not Celery or Redis: this product's
scale does not justify a broker yet, and a single worker guarantees that the
in-process loop cannot double-tick with itself.

Startup and shutdown are idempotent, and the lifespan hook owns the lifecycle.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import suppress
from datetime import datetime

from sqlalchemy.orm import Session, sessionmaker

from app.automation.engine import TickResult, process_tick
from app.automation.providers import EmailProvider
from app.core.config import Settings

logger = logging.getLogger(__name__)


class AutomationScheduler:
    def __init__(
        self,
        session_factory: sessionmaker[Session],
        settings: Settings,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._task: asyncio.Task[None] | None = None
        self._stop: asyncio.Event | None = None

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        if not self._settings.scheduler_enabled:
            logger.info("Automation scheduler disabled by configuration")
            return
        if self.running:
            return
        self._stop = asyncio.Event()
        self._task = asyncio.create_task(
            self._loop(), name="leadflow-automation-scheduler"
        )
        logger.info(
            "Automation scheduler started (poll=%ss, batch=%s)",
            self._settings.scheduler_poll_seconds,
            self._settings.scheduler_batch_size,
        )

    async def stop(self) -> None:
        stop = self._stop
        task = self._task
        if stop is not None:
            stop.set()
        if task is None:
            return
        try:
            await asyncio.wait_for(task, timeout=10)
        except TimeoutError:
            logger.warning("Automation scheduler did not stop in time; cancelling")
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        finally:
            self._task = None
            self._stop = None
            logger.info("Automation scheduler stopped")

    async def _loop(self) -> None:
        assert self._stop is not None
        while not self._stop.is_set():
            await self._run_once()
            try:
                await asyncio.wait_for(
                    self._stop.wait(),
                    timeout=self._settings.scheduler_poll_seconds,
                )
            except TimeoutError:
                continue

    async def _run_once(self) -> None:
        if self._stop is not None and self._stop.is_set():
            return
        try:
            await asyncio.to_thread(
                process_tick,
                self._session_factory,
                self._settings,
            )
        except Exception:
            # A failed tick must never kill the loop; the next tick tries again.
            logger.exception("Automation scheduler tick failed")

    def tick_once(
        self,
        *,
        now: datetime | None = None,
        provider: EmailProvider | None = None,
    ) -> TickResult:
        """Synchronous tick used by tests and maintenance commands."""

        return process_tick(
            self._session_factory,
            self._settings,
            provider=provider,
            now=now,
        )


__all__ = ["AutomationScheduler"]
