"""Health and readiness endpoints.

``/health`` is liveness only. ``/health/ready`` executes ``SELECT 1`` and fails
with the standard 503 envelope when the database is unreachable.
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.database.initialization import verify_database_connection
from app.database.types import utcnow
from app.schemas.common import ErrorEnvelope, HealthResponse, ReadinessResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Liveness check",
    description="Reports that the process is running. It does not touch the database.",
)
def health(request: Request) -> HealthResponse:
    settings = request.app.state.settings
    return HealthResponse(status="ok", version=settings.app_version, time=utcnow())


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    summary="Readiness check",
    description="Executes SELECT 1 against the configured database.",
    responses={
        503: {
            "model": ErrorEnvelope,
            "description": "The database is unavailable.",
        }
    },
)
def readiness(request: Request) -> ReadinessResponse:
    verify_database_connection(request.app.state.session_factory)
    return ReadinessResponse(status="ok", database="ok")
