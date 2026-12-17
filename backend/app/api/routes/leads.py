"""Lead pipeline endpoints."""

from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_active_principal
from app.api.query import parse_csv
from app.database.session import get_db
from app.models.enums import LeadPriority, LeadSource, LeadStatus
from app.schemas.common import ErrorEnvelope, Page
from app.schemas.lead import (
    BulkLeadUpdate,
    BulkResult,
    LeadCreate,
    LeadDetailRead,
    LeadRead,
    LeadUpdate,
)
from app.services import idempotency
from app.services import leads as lead_service

router = APIRouter(prefix="/leads", tags=["Leads"])

_AUTH_ERRORS = {
    401: {"model": ErrorEnvelope, "description": "Authentication required."},
    404: {"model": ErrorEnvelope, "description": "Lead not found in this workspace."},
    429: {"model": ErrorEnvelope, "description": "Too many requests."},
}


@router.get(
    "",
    response_model=Page[LeadRead],
    summary="List, search, filter and sort leads",
    responses=_AUTH_ERRORS,
)
def list_leads(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    q: Annotated[str | None, Query(min_length=1, max_length=120)] = None,
    status: Annotated[
        str | None, Query(description="CSV of lead statuses")
    ] = None,
    priority: Annotated[
        str | None, Query(description="CSV of priorities")
    ] = None,
    source: Annotated[str | None, Query(description="CSV of sources")] = None,
    owner_id: Annotated[UUID | None, Query()] = None,
    has_follow_up: Annotated[bool | None, Query()] = None,
    created_from: Annotated[date | None, Query()] = None,
    created_to: Annotated[date | None, Query()] = None,
    sort: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[LeadRead]:
    statuses = parse_csv(
        status, {item.value for item in LeadStatus}, field="status"
    )
    priorities = parse_csv(
        priority, {item.value for item in LeadPriority}, field="priority"
    )
    sources = parse_csv(source, {item.value for item in LeadSource}, field="source")
    return lead_service.list_leads(
        db,
        principal.organization_id,
        q=q,
        statuses=statuses,
        priorities=priorities,
        sources=sources,
        owner_id=owner_id,
        has_follow_up=has_follow_up,
        created_from=created_from,
        created_to=created_to,
        sort=sort,
        page=page,
        page_size=page_size,
        timezone_name=principal.user.organization.timezone,
    )


@router.post(
    "",
    response_model=LeadRead,
    status_code=201,
    summary="Create a lead",
    responses={
        409: {
            "model": ErrorEnvelope,
            "description": "A similar active lead already exists.",
        },
        **_AUTH_ERRORS,
    },
)
def create_lead(
    payload: LeadCreate,
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    allow_duplicate: bool = Query(
        default=False,
        description="Create anyway when the email or phone already exists.",
    ),
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key")
    ] = None,
) -> LeadRead:
    settings = request.app.state.settings
    reservation = None
    if idempotency_key:
        key = idempotency.normalise_key(idempotency_key)
        replay, reservation = idempotency.begin(
            db,
            organization_id=principal.organization_id,
            endpoint="POST /leads",
            key=key,
            request_hash_value=idempotency.request_hash(
                {
                    **payload.model_dump(mode="json"),
                    "allow_duplicate": allow_duplicate,
                }
            ),
            settings=settings,
        )
        if replay is not None:
            response.status_code = replay.status_code
            response.headers["Idempotent-Replay"] = "true"
            return LeadRead.model_validate(replay.body)

    try:
        lead = lead_service.create_lead(
            db,
            organization_id=principal.organization_id,
            actor=principal.user,
            payload=payload,
            allow_duplicate=allow_duplicate,
        )
        result = lead_service.read_lead(db, lead)
        if reservation is not None:
            idempotency.complete(
                db,
                reservation,
                status_code=201,
                body=result.model_dump(mode="json"),
            )
        return result
    except Exception:
        if reservation is not None:
            idempotency.abort(db, reservation)
        raise


@router.post(
    "/bulk",
    response_model=BulkResult,
    summary="Archive, restore, assign or update many leads",
    responses=_AUTH_ERRORS,
)
def bulk_update_leads(
    payload: BulkLeadUpdate,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> BulkResult:
    return lead_service.bulk_update(
        db, principal.organization_id, payload, principal.user
    )


@router.get(
    "/{lead_id}",
    response_model=LeadDetailRead,
    summary="Read one lead with counts and recent activity",
    responses=_AUTH_ERRORS,
)
def get_lead(
    lead_id: UUID,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> LeadDetailRead:
    lead = lead_service.get_lead(db, principal.organization_id, lead_id)
    return lead_service.lead_detail(db, lead)


@router.patch(
    "/{lead_id}",
    response_model=LeadRead,
    summary="Update a lead",
    responses={
        409: {
            "model": ErrorEnvelope,
            "description": "Illegal lead status transition.",
        },
        **_AUTH_ERRORS,
    },
)
def update_lead(
    lead_id: UUID,
    payload: LeadUpdate,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> LeadRead:
    lead = lead_service.get_lead(db, principal.organization_id, lead_id)
    updated = lead_service.update_lead(db, lead, payload, principal.user)
    return lead_service.read_lead(db, updated)


@router.delete(
    "/{lead_id}",
    status_code=204,
    summary="Soft-delete a lead",
    responses=_AUTH_ERRORS,
)
def delete_lead(
    lead_id: UUID,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    lead = lead_service.get_lead(db, principal.organization_id, lead_id)
    lead_service.delete_lead(db, lead)
    return Response(status_code=204)


__all__ = ["router"]
