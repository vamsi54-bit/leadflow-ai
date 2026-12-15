"""Unauthenticated public enquiry form."""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import client_ip, enforce_rate_limit
from app.core.rate_limit import RateLimiter
from app.database.session import get_db
from app.schemas.common import ErrorEnvelope
from app.schemas.public import EnquiryCreate, EnquiryResult, PublicFormInfo
from app.services import enquiries as enquiry_service

router = APIRouter(prefix="/public/forms", tags=["Public"])


@router.get(
    "/{form_key}",
    response_model=PublicFormInfo,
    summary="Read the public enquiry form",
    responses={
        404: {"model": ErrorEnvelope, "description": "Unknown form key."},
        429: {"model": ErrorEnvelope, "description": "Too many requests."},
    },
)
def read_form(form_key: str, db: Annotated[Session, Depends(get_db)]) -> PublicFormInfo:
    return enquiry_service.form_info(db, form_key)


@router.post(
    "/{form_key}/enquiries",
    response_model=EnquiryResult,
    status_code=201,
    summary="Submit a public enquiry",
    responses={
        404: {"model": ErrorEnvelope, "description": "Unknown form key."},
        422: {"model": ErrorEnvelope, "description": "Invalid enquiry details."},
        429: {"model": ErrorEnvelope, "description": "Too many requests."},
    },
)
def submit_enquiry(
    form_key: str,
    payload: EnquiryCreate,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> EnquiryResult:
    settings = request.app.state.settings
    enforce_rate_limit(
        request,
        bucket=(
            "public:enquiry:"
            f"{RateLimiter.hash_identifier(client_ip(request))}"
        ),
        limit=settings.enquiry_rate_limit_per_hour,
        window=timedelta(hours=1),
    )
    return enquiry_service.submit(db, form_key, payload)


__all__ = ["router"]
