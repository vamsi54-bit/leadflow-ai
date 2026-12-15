"""Dashboard aggregates for the signed-in workspace."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_active_principal
from app.database.session import get_db
from app.schemas.activity import ActivityRead
from app.schemas.common import ErrorEnvelope
from app.schemas.dashboard import DashboardSummary, SourcesResponse, TrendsResponse
from app.schemas.follow_up import FollowUpRead
from app.services import dashboard as dashboard_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

_AUTH_ERRORS = {
    401: {"model": ErrorEnvelope, "description": "Authentication required."},
    422: {"model": ErrorEnvelope, "description": "Unsupported period."},
    429: {"model": ErrorEnvelope, "description": "Too many requests."},
}


@router.get(
    "/summary",
    response_model=DashboardSummary,
    summary="Headline counts for the selected period",
    responses=_AUTH_ERRORS,
)
def summary(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    days: Annotated[int, Query(ge=1, le=366)] = 7,
) -> DashboardSummary:
    return dashboard_service.summary(
        db,
        principal.organization_id,
        days=days,
        timezone_name=principal.user.organization.timezone,
    )


@router.get(
    "/trends",
    response_model=TrendsResponse,
    summary="Daily enquiry and conversion trend",
    responses=_AUTH_ERRORS,
)
def trends(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    days: Annotated[int, Query(ge=1, le=366)] = 7,
) -> TrendsResponse:
    return dashboard_service.trends(
        db,
        principal.organization_id,
        days=days,
        timezone_name=principal.user.organization.timezone,
    )


@router.get(
    "/sources",
    response_model=SourcesResponse,
    summary="Enquiry source distribution for the selected period",
    responses=_AUTH_ERRORS,
)
def sources(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    days: Annotated[int, Query(ge=1, le=366)] = 7,
) -> SourcesResponse:
    return dashboard_service.sources(
        db,
        principal.organization_id,
        days=days,
        timezone_name=principal.user.organization.timezone,
    )


@router.get(
    "/upcoming-follow-ups",
    response_model=list[FollowUpRead],
    summary="Pending follow-ups ordered by due time",
    responses=_AUTH_ERRORS,
)
def upcoming_follow_ups(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> list[FollowUpRead]:
    return dashboard_service.upcoming_follow_ups(
        db, principal.organization_id, limit=limit
    )


@router.get(
    "/recent-activity",
    response_model=list[ActivityRead],
    summary="Workspace-wide recent activity",
    responses=_AUTH_ERRORS,
)
def recent_activity(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> list[ActivityRead]:
    return dashboard_service.recent_activity(
        db, principal.organization_id, limit=limit
    )


__all__ = ["router"]
