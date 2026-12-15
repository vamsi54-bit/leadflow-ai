"""Workspace profile endpoints (owner only in v1)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import Principal, require_owner
from app.database.session import get_db
from app.schemas.common import ErrorEnvelope
from app.schemas.organization import OrganizationDetailRead, OrganizationUpdate
from app.services import organizations as organization_service

router = APIRouter(prefix="/organizations", tags=["Organizations"])

_AUTH_ERRORS = {
    401: {"model": ErrorEnvelope, "description": "Authentication required."},
    403: {"model": ErrorEnvelope, "description": "Owner role required."},
    429: {"model": ErrorEnvelope, "description": "Too many requests."},
}


@router.get(
    "/me",
    response_model=OrganizationDetailRead,
    summary="Read the current workspace",
    responses=_AUTH_ERRORS,
)
def read_organization(
    request: Request,
    principal: Annotated[Principal, Depends(require_owner)],
) -> OrganizationDetailRead:
    return organization_service.to_organization_detail(
        principal.user.organization, request.app.state.settings
    )


@router.patch(
    "/me",
    response_model=OrganizationDetailRead,
    summary="Update the current workspace",
    responses=_AUTH_ERRORS,
)
def update_organization(
    payload: OrganizationUpdate,
    request: Request,
    principal: Annotated[Principal, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
) -> OrganizationDetailRead:
    organization = organization_service.update_organization(
        db, principal.user.organization, payload
    )
    return organization_service.to_organization_detail(
        organization, request.app.state.settings
    )


__all__ = ["router"]
