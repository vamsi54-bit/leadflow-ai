"""Lead note endpoints.

The canonical paths are ``/notes/{note_id}`` as documented in the API
specification. Nested ``/leads/{lead_id}/notes/{note_id}`` aliases are also
provided for clients that keep notes under their lead.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_active_principal
from app.database.session import get_db
from app.schemas.common import ErrorEnvelope, Page
from app.schemas.note import NoteCreate, NoteRead, NoteUpdate
from app.services import leads as lead_service

router = APIRouter(tags=["Leads"])

_AUTH_ERRORS = {
    401: {"model": ErrorEnvelope, "description": "Authentication required."},
    404: {"model": ErrorEnvelope, "description": "Note or lead not found in this workspace."},
    429: {"model": ErrorEnvelope, "description": "Too many requests."},
}


@router.get(
    "/leads/{lead_id}/notes",
    response_model=Page[NoteRead],
    summary="List the notes on a lead",
    responses=_AUTH_ERRORS,
)
def list_notes(
    lead_id: UUID,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[NoteRead]:
    lead = lead_service.get_lead(db, principal.organization_id, lead_id)
    return lead_service.list_notes(
        db, lead, page=page, page_size=page_size
    )


@router.post(
    "/leads/{lead_id}/notes",
    response_model=NoteRead,
    status_code=201,
    summary="Add a note to a lead",
    responses=_AUTH_ERRORS,
)
def create_note(
    lead_id: UUID,
    payload: NoteCreate,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> NoteRead:
    lead = lead_service.get_lead(db, principal.organization_id, lead_id)
    note = lead_service.create_note(db, lead, principal.user, payload.body)
    return lead_service.to_note_read(note)


def _update_note(
    db: Session,
    principal: Principal,
    note_id: UUID,
    payload: NoteUpdate,
    *,
    lead_id: UUID | None = None,
) -> NoteRead:
    note = lead_service.get_note(
        db, principal.organization_id, note_id, lead_id=lead_id
    )
    updated = lead_service.update_note(db, note, principal.user, payload.body)
    return lead_service.to_note_read(updated)


@router.patch(
    "/notes/{note_id}",
    response_model=NoteRead,
    summary="Update a note",
    responses=_AUTH_ERRORS,
)
def update_note(
    note_id: UUID,
    payload: NoteUpdate,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> NoteRead:
    return _update_note(db, principal, note_id, payload)


@router.patch(
    "/leads/{lead_id}/notes/{note_id}",
    response_model=NoteRead,
    summary="Update a note under its lead",
    responses=_AUTH_ERRORS,
)
def update_note_nested(
    lead_id: UUID,
    note_id: UUID,
    payload: NoteUpdate,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> NoteRead:
    return _update_note(db, principal, note_id, payload, lead_id=lead_id)


def _delete_note(
    db: Session,
    principal: Principal,
    note_id: UUID,
    *,
    lead_id: UUID | None = None,
) -> Response:
    note = lead_service.get_note(
        db, principal.organization_id, note_id, lead_id=lead_id
    )
    lead_service.delete_note(db, note, principal.user)
    return Response(status_code=204)


@router.delete(
    "/notes/{note_id}",
    status_code=204,
    summary="Delete a note",
    responses=_AUTH_ERRORS,
)
def delete_note(
    note_id: UUID,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    return _delete_note(db, principal, note_id)


@router.delete(
    "/leads/{lead_id}/notes/{note_id}",
    status_code=204,
    summary="Delete a note under its lead",
    responses=_AUTH_ERRORS,
)
def delete_note_nested(
    lead_id: UUID,
    note_id: UUID,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    return _delete_note(db, principal, note_id, lead_id=lead_id)


__all__ = ["router"]
