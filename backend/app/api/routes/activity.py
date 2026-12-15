"""Read-only lead activity feed."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_active_principal
from app.api.query import parse_csv
from app.database.session import get_db
from app.models.enums import ActivityType
from app.schemas.activity import ActivityRead
from app.schemas.common import ErrorEnvelope, Page
from app.services import leads as lead_service

router = APIRouter(tags=["Leads"])

_AUTH_ERRORS = {
    401: {"model": ErrorEnvelope, "description": "Authentication required."},
    404: {"model": ErrorEnvelope, "description": "Lead not found in this workspace."},
    429: {"model": ErrorEnvelope, "description": "Too many requests."},
}


@router.get(
    "/leads/{lead_id}/activity",
    response_model=Page[ActivityRead],
    summary="List a lead's activity trail",
    responses=_AUTH_ERRORS,
)
def list_activity(
    lead_id: UUID,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    activity_type: Annotated[str | None, Query(alias="type")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[ActivityRead]:
    types = parse_csv(
        activity_type, {item.value for item in ActivityType}, field="type"
    )
    lead = lead_service.get_lead(db, principal.organization_id, lead_id)
    return lead_service.list_activity(
        db,
        lead,
        types=types,
        page=page,
        page_size=page_size,
    )


__all__ = ["router"]
