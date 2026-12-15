"""Follow-up lifecycle endpoints."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_active_principal
from app.database.session import get_db
from app.schemas.common import ErrorEnvelope
from app.schemas.follow_up import (
    FollowUpCreate,
    FollowUpListRead,
    FollowUpRead,
    FollowUpReopen,
    FollowUpScope,
    FollowUpUpdate,
)
from app.services import follow_ups as follow_up_service

router = APIRouter(prefix="/follow-ups", tags=["Follow-ups"])

_AUTH_ERRORS = {
    401: {"model": ErrorEnvelope, "description": "Authentication required."},
    404: {"model": ErrorEnvelope, "description": "Follow-up not found in this workspace."},
    429: {"model": ErrorEnvelope, "description": "Too many requests."},
}


@router.get(
    "",
    response_model=FollowUpListRead,
    summary="List follow-ups by bucket, owner or lead",
    responses=_AUTH_ERRORS,
)
def list_follow_ups(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    scope: Annotated[FollowUpScope, Query()] = FollowUpScope.ALL,
    lead_id: Annotated[UUID | None, Query()] = None,
    assigned_to: Annotated[UUID | None, Query()] = None,
    sort: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> FollowUpListRead:
    return follow_up_service.list_follow_ups(
        db,
        principal.organization_id,
        scope=scope,
        lead_id=lead_id,
        assigned_to=assigned_to,
        sort=sort,
        page=page,
        page_size=page_size,
        timezone_name=principal.user.organization.timezone,
    )


@router.post(
    "",
    response_model=FollowUpRead,
    status_code=201,
    summary="Schedule a follow-up",
    responses={
        409: {
            "model": ErrorEnvelope,
            "description": "A pending follow-up already exists for this lead.",
        },
        **_AUTH_ERRORS,
    },
)
def create_follow_up(
    payload: FollowUpCreate,
    request: Request,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> FollowUpRead:
    settings = request.app.state.settings
    follow_up = follow_up_service.create_follow_up(
        db,
        organization_id=principal.organization_id,
        actor=principal.user,
        payload=payload,
        min_lead_minutes=settings.follow_up_min_lead_minutes,
    )
    return follow_up_service.to_follow_up_read(follow_up)


@router.get(
    "/{follow_up_id}",
    response_model=FollowUpRead,
    summary="Read one follow-up",
    responses=_AUTH_ERRORS,
)
def get_follow_up(
    follow_up_id: UUID,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> FollowUpRead:
    follow_up = follow_up_service.get_follow_up(
        db, principal.organization_id, follow_up_id
    )
    return follow_up_service.to_follow_up_read(follow_up)


@router.patch(
    "/{follow_up_id}",
    response_model=FollowUpRead,
    summary="Reschedule or edit a pending follow-up",
    responses={
        409: {
            "model": ErrorEnvelope,
            "description": "Only a pending follow-up can be updated.",
        },
        **_AUTH_ERRORS,
    },
)
def update_follow_up(
    follow_up_id: UUID,
    payload: FollowUpUpdate,
    request: Request,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> FollowUpRead:
    settings = request.app.state.settings
    follow_up = follow_up_service.get_follow_up(
        db, principal.organization_id, follow_up_id
    )
    updated = follow_up_service.update_follow_up(
        db,
        follow_up,
        payload,
        principal.user,
        min_lead_minutes=settings.follow_up_min_lead_minutes,
    )
    return follow_up_service.to_follow_up_read(updated)


@router.post(
    "/{follow_up_id}/complete",
    status_code=204,
    summary="Complete a pending follow-up",
    responses={
        409: {
            "model": ErrorEnvelope,
            "description": "Only a pending follow-up can be completed.",
        },
        **_AUTH_ERRORS,
    },
)
def complete_follow_up(
    follow_up_id: UUID,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    follow_up = follow_up_service.get_follow_up(
        db, principal.organization_id, follow_up_id
    )
    follow_up_service.complete_follow_up(db, follow_up, principal.user)
    return Response(status_code=204)


@router.post(
    "/{follow_up_id}/cancel",
    status_code=204,
    summary="Cancel a pending follow-up",
    responses={
        409: {
            "model": ErrorEnvelope,
            "description": "Only a pending follow-up can be cancelled.",
        },
        **_AUTH_ERRORS,
    },
)
def cancel_follow_up(
    follow_up_id: UUID,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    follow_up = follow_up_service.get_follow_up(
        db, principal.organization_id, follow_up_id
    )
    follow_up_service.cancel_follow_up(db, follow_up, principal.user)
    return Response(status_code=204)


@router.post(
    "/{follow_up_id}/reopen",
    status_code=204,
    summary="Reopen a completed follow-up",
    responses={
        409: {
            "model": ErrorEnvelope,
            "description": "Only a completed follow-up can be reopened.",
        },
        **_AUTH_ERRORS,
    },
)
def reopen_follow_up(
    follow_up_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    payload: FollowUpReopen | None = None,
) -> Response:
    settings = request.app.state.settings
    follow_up = follow_up_service.get_follow_up(
        db, principal.organization_id, follow_up_id
    )
    follow_up_service.reopen_follow_up(
        db,
        follow_up,
        principal.user,
        payload or FollowUpReopen(),
        min_lead_minutes=settings.follow_up_min_lead_minutes,
    )
    return Response(status_code=204)


__all__ = ["router"]
