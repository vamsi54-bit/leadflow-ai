"""Automation execution, delivery and scheduling."""

from app.automation.engine import (
    ExecutionSummary,
    TickResult,
    execute_pending_runs,
    execute_run,
    process_tick,
    recover_stale_runs,
)
from app.automation.providers import (
    DeliveryResult,
    EmailProvider,
    ProviderError,
    RecordedOnlyProvider,
    get_email_provider,
)
from app.automation.scheduler import AutomationScheduler

__all__ = [
    "AutomationScheduler",
    "DeliveryResult",
    "EmailProvider",
    "ExecutionSummary",
    "ProviderError",
    "RecordedOnlyProvider",
    "TickResult",
    "execute_pending_runs",
    "execute_run",
    "get_email_provider",
    "process_tick",
    "recover_stale_runs",
]
