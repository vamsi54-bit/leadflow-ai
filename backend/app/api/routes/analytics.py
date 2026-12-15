"""Date-ranged analytics endpoints."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_active_principal
from app.database.session import get_db
from app.schemas.analytics import (
    AnalyticsOverview,
    BreakdownResponse,
    FollowUpAnalytics,
    TimeseriesResponse,
)
from app.schemas.common import ErrorEnvelope
from app.services import analytics as analytics_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])

_ANALYTICS_ERRORS = {
    400: {"model": ErrorEnvelope, "description": "Invalid date range."},
    401: {"model": ErrorEnvelope, "description": "Authentication required."},
    422: {"model": ErrorEnvelope, "description": "Unsupported interval or dimension."},
    429: {"model": ErrorEnvelope, "description": "Too many requests."},
}


@router.get(
    "/overview",
    response_model=AnalyticsOverview,
    summary="Headline analytics for a date range",
    responses=_ANALYTICS_ERRORS,
)
def overview(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: Annotated[date | None, Query()] = None,
) -> AnalyticsOverview:
    return analytics_service.overview(
        db,
        principal.organization_id,
        from_=from_,
        to=to,
        timezone_name=principal.user.organization.timezone,
    )


@router.get(
    "/timeseries",
    response_model=TimeseriesResponse,
    summary="Zero-filled enquiry and conversion series",
    responses=_ANALYTICS_ERRORS,
)
def timeseries(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: Annotated[date | None, Query()] = None,
    interval: Annotated[Literal["day", "week", "month"], Query()] = "day",
) -> TimeseriesResponse:
    return analytics_service.timeseries(
        db,
        principal.organization_id,
        from_=from_,
        to=to,
        interval=interval,
        timezone_name=principal.user.organization.timezone,
    )


@router.get(
    "/breakdown",
    response_model=BreakdownResponse,
    summary="Distribution by status, source or course",
    responses=_ANALYTICS_ERRORS,
)
def breakdown(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    dimension: Annotated[Literal["status", "source", "course"], Query()],
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: Annotated[date | None, Query()] = None,
) -> BreakdownResponse:
    return analytics_service.breakdown(
        db,
        principal.organization_id,
        from_=from_,
        to=to,
        dimension=dimension,
        timezone_name=principal.user.organization.timezone,
    )


@router.get(
    "/follow-ups",
    response_model=FollowUpAnalytics,
    summary="Follow-up completion and overdue analytics",
    responses=_ANALYTICS_ERRORS,
)
def follow_ups(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: Annotated[date | None, Query()] = None,
) -> FollowUpAnalytics:
    return analytics_service.follow_ups(
        db,
        principal.organization_id,
        from_=from_,
        to=to,
        timezone_name=principal.user.organization.timezone,
    )


__all__ = ["router"]
