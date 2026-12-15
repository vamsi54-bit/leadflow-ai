"""Bootstrap metadata for the frontend."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_active_principal
from app.database.session import get_db
from app.models.enums import ContactMethod, FollowUpStatus, LeadPriority, LeadSource, LeadStatus
from app.models.user import User
from app.schemas.common import ErrorEnvelope, MetaEnums
from app.schemas.user import OwnerRead

router = APIRouter(prefix="/meta", tags=["Meta"])

COURSE_SUGGESTIONS = [
    "JEE",
    "NEET",
    "IELTS",
    "Foundation",
    "General enquiry",
]


@router.get(
    "/enums",
    response_model=MetaEnums,
    summary="Return the canonical enum values",
    responses={
        401: {"model": ErrorEnvelope, "description": "Authentication required."},
        429: {"model": ErrorEnvelope, "description": "Too many requests."},
    },
)
def read_enums(
    _principal: Annotated[Principal, Depends(get_active_principal)],
) -> MetaEnums:
    return MetaEnums(
        lead_status=[item.value for item in LeadStatus],
        lead_priority=[item.value for item in LeadPriority],
        lead_source=[item.value for item in LeadSource],
        contact_method=[item.value for item in ContactMethod],
        course_suggestions=COURSE_SUGGESTIONS,
        follow_up_status=[item.value for item in FollowUpStatus],
    )


@router.get(
    "/owners",
    response_model=list[OwnerRead],
    summary="List active members who can own a lead",
    responses={
        401: {"model": ErrorEnvelope, "description": "Authentication required."},
        429: {"model": ErrorEnvelope, "description": "Too many requests."},
    },
)
def read_owners(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> list[OwnerRead]:
    rows = db.scalars(
        select(User)
        .where(
            User.organization_id == principal.organization_id,
            User.is_active.is_(True),
        )
        .order_by(User.name.asc(), User.id.asc())
    ).all()
    return [OwnerRead.model_validate(row) for row in rows]


__all__ = ["router"]
