"""Unauthenticated public enquiry form."""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import client_ip, enforce_rate_limits
from app.core.rate_limit import RateLimiter, RateLimitRule
from app.database.session import get_db
from app.schemas.common import ErrorEnvelope
from app.schemas.public import EnquiryCreate, EnquiryResult, PublicFormInfo
from app.services import enquiries as enquiry_service
from app.services import idempotency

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
def read_form(
    form_key: str,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> PublicFormInfo:
    settings = request.app.state.settings
    enforce_rate_limits(
        request,
        [
            RateLimitRule(
                bucket=(
                    "public:form:"
                    f"{RateLimiter.hash_identifier(client_ip(request))}:"
                    f"{RateLimiter.hash_identifier(form_key)}"
                ),
                limit=settings.public_form_rate_limit_per_hour,
                window=timedelta(hours=1),
            )
        ],
    )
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
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key")
    ] = None,
) -> EnquiryResult:
    settings = request.app.state.settings

    reservation = None
    if idempotency_key:
        # A replay is a read of a stored response, so it must not spend a new
        # rate-limit slot. Check it before the quota buckets are consumed.
        organization = enquiry_service.organization_for_form(db, form_key)
        key = idempotency.normalise_key(idempotency_key)
        replay, reservation = idempotency.begin(
            db,
            organization_id=organization.id,
            endpoint=(
                "POST /public/forms/enquiries:"
                f"{RateLimiter.hash_identifier(form_key)}"
            ),
            key=key,
            request_hash_value=idempotency.request_hash(
                payload.model_dump(mode="json")
            ),
            settings=settings,
        )
        if replay is not None:
            response.status_code = replay.status_code
            response.headers["Idempotent-Replay"] = "true"
            return EnquiryResult.model_validate(replay.body)

    rules = [
        RateLimitRule(
            bucket=(
                "public:enquiry:"
                f"{RateLimiter.hash_identifier(client_ip(request))}"
            ),
            limit=settings.enquiry_rate_limit_per_hour,
            window=timedelta(hours=1),
        )
    ]
    identifier = "|".join(
        part
        for part in (
            str(payload.email) if payload.email else "",
            payload.phone or "",
        )
        if part
    )
    if identifier:
        rules.append(
            RateLimitRule(
                bucket=(
                    "public:enquiry:identifier:"
                    f"{RateLimiter.hash_identifier(identifier)}"
                ),
                limit=settings.enquiry_identifier_rate_limit_per_hour,
                window=timedelta(hours=1),
            )
        )
    # Both buckets are consumed in one transaction: a blocked identifier does
    # not spend the IP budget, and a blocked IP does not spend the identifier
    # budget.
    try:
        enforce_rate_limits(request, rules)
        result = enquiry_service.submit(db, form_key, payload)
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


__all__ = ["router"]
