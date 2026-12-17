"""Authenticated trigger for external free-tier cron callers.

Free Render web services spin down after inactivity, which pauses the in-process
scheduler. An external cron (for example the prepared GitHub Actions workflow)
can POST here to run the same idempotent tick. The route is disabled unless a
strong shared token is configured and never accepts unauthenticated requests.
"""

from __future__ import annotations

import hmac
from typing import Annotated

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel

from app.automation.engine import process_tick
from app.core.errors import NotFoundError, UnauthorizedError

router = APIRouter(tags=["Internal"])


class ExecutionSummaryResponse(BaseModel):
    selected: int
    succeeded: int
    failed: int
    skipped: int
    already_claimed: int
    not_found: int


class SchedulerTickResponse(BaseModel):
    recovered: int
    enqueued_follow_ups: int
    enqueued_inactive_leads: int
    pruned_rate_limit_events: int
    purged_records: int
    execution: ExecutionSummaryResponse


@router.post(
    "/internal/scheduler/tick",
    response_model=SchedulerTickResponse,
    summary="Run one authenticated scheduler tick",
    description=(
        "Runs the same atomic, idempotent automation tick as the in-process "
        "scheduler. Requires the X-Scheduler-Token header; returns 404 when no "
        "trigger token is configured."
    ),
)
def scheduler_tick(
    request: Request,
    scheduler_token: Annotated[str | None, Header(alias="X-Scheduler-Token")] = None,
) -> SchedulerTickResponse:
    settings = request.app.state.settings
    expected = settings.scheduler_trigger_token
    if not expected:
        raise NotFoundError()

    provided = scheduler_token or ""
    if not provided or not _token_matches(provided, expected):
        raise UnauthorizedError(
            "Valid scheduler credentials are required.",
            headers={"WWW-Authenticate": "Scheduler"},
        )

    result = process_tick(request.app.state.session_factory, settings)
    execution = result.execution
    return SchedulerTickResponse(
        recovered=result.recovered,
        enqueued_follow_ups=result.enqueued_follow_ups,
        enqueued_inactive_leads=result.enqueued_inactive_leads,
        pruned_rate_limit_events=result.pruned_rate_limit_events,
        purged_records=result.purged_records,
        execution=ExecutionSummaryResponse(
            selected=execution.selected,
            succeeded=execution.succeeded,
            failed=execution.failed,
            skipped=execution.skipped,
            already_claimed=execution.already_claimed,
            not_found=execution.not_found,
        ),
    )


def _token_matches(provided: str, expected: str) -> bool:
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


__all__ = ["router"]
