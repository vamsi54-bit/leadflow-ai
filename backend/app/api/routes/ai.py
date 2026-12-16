"""AI assistant endpoints.

Generation is available only when a provider is configured; otherwise the
documented ``503 ai_unavailable`` envelope is returned. Stored suggestions are
always listable, applicable (where meaningful) and dismissible so a human can
finish reviewing work that already exists.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_active_principal
from app.core.errors import RateLimitedError
from app.core.rate_limit import RateLimiter, RateLimitRule
from app.database.session import get_db
from app.models.enums import AISuggestionKind
from app.schemas.ai import (
    AIStatusRead,
    AISuggestionApplyResult,
    AISuggestionRead,
    ReplyDraftRequest,
)
from app.schemas.common import ErrorEnvelope, Page
from app.services import ai as ai_service
from app.services import leads as lead_service

router = APIRouter(prefix="/ai", tags=["AI"])

_AI_ERRORS = {
    401: {"model": ErrorEnvelope, "description": "Authentication required."},
    404: {"model": ErrorEnvelope, "description": "Lead or suggestion not found."},
    409: {"model": ErrorEnvelope, "description": "Suggestion already decided."},
    422: {"model": ErrorEnvelope, "description": "Invalid suggestion request."},
    429: {
        "model": ErrorEnvelope,
        "description": "Rate limited locally or by the AI provider's quota.",
    },
    502: {"model": ErrorEnvelope, "description": "Model output failed validation."},
    503: {"model": ErrorEnvelope, "description": "AI provider is unavailable."},
    504: {"model": ErrorEnvelope, "description": "The AI provider timed out."},
}


@router.get(
    "/status",
    response_model=AIStatusRead,
    summary="Report whether AI generation is available",
    responses=_AI_ERRORS,
)
def read_status(
    request: Request,
    _principal: Annotated[Principal, Depends(get_active_principal)],
) -> AIStatusRead:
    return ai_service.status(request.app.state.settings)


def _list(
    db: Session,
    organization_id: UUID,
    *,
    lead_id: UUID | None,
    kind: AISuggestionKind | None,
    page: int,
    page_size: int,
) -> Page[AISuggestionRead]:
    return ai_service.list_suggestions(
        db,
        organization_id,
        lead_id=lead_id,
        kind=kind,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/suggestions",
    response_model=Page[AISuggestionRead],
    summary="List stored AI suggestions",
    responses=_AI_ERRORS,
)
def list_suggestions(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    lead_id: Annotated[UUID | None, Query()] = None,
    kind: Annotated[AISuggestionKind | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[AISuggestionRead]:
    return _list(
        db,
        principal.organization_id,
        lead_id=lead_id,
        kind=kind,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/leads/{lead_id}/suggestions",
    response_model=Page[AISuggestionRead],
    summary="List stored AI suggestions for one lead",
    responses=_AI_ERRORS,
)
def list_lead_suggestions(
    lead_id: UUID,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    kind: Annotated[AISuggestionKind | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[AISuggestionRead]:
    lead_service.get_lead(db, principal.organization_id, lead_id)
    return _list(
        db,
        principal.organization_id,
        lead_id=lead_id,
        kind=kind,
        page=page,
        page_size=page_size,
    )


def _enforce_ai_rate_limits(request: Request, principal: Principal) -> None:
    settings = request.app.state.settings
    decision = RateLimiter(request.app.state.session_factory).consume_many(
        [
            RateLimitRule(
                bucket=f"ai:user:{principal.user_id}",
                limit=settings.ai_rate_limit_per_user_per_hour,
                window=timedelta(hours=1),
            ),
            RateLimitRule(
                bucket=f"ai:workspace:{principal.organization_id}",
                limit=settings.ai_rate_limit_per_workspace_per_day,
                window=timedelta(days=1),
            ),
            RateLimitRule(
                bucket="ai:global",
                limit=settings.ai_rate_limit_global_per_day,
                window=timedelta(days=1),
            ),
        ]
    )
    if decision.allowed:
        return
    raise RateLimitedError(
        retry_after=decision.retry_after,
        limit=decision.limit,
        remaining=0,
        reset_at=decision.reset_at.isoformat().replace("+00:00", "Z"),
    )


def _generate(
    request: Request,
    principal: Principal,
    db: Session,
    lead_id: UUID,
    *,
    kind: AISuggestionKind,
    tone: str = "professional",
) -> AISuggestionRead:
    _enforce_ai_rate_limits(request, principal)
    lead = lead_service.get_lead(db, principal.organization_id, lead_id)
    return ai_service.generate(
        db,
        settings=request.app.state.settings,
        organization_id=principal.organization_id,
        lead=lead,
        kind=kind,
        actor=principal.user,
        tone=tone,
        provider=getattr(request.app.state, "ai_provider", None),
    )


@router.post(
    "/leads/{lead_id}/summary",
    response_model=AISuggestionRead,
    summary="Generate a lead summary suggestion",
    responses=_AI_ERRORS,
)
def summarize(
    lead_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> AISuggestionRead:
    return _generate(request, principal, db, lead_id, kind=AISuggestionKind.SUMMARY)


@router.post(
    "/leads/{lead_id}/insights",
    response_model=AISuggestionRead,
    summary="Generate lead insights",
    responses=_AI_ERRORS,
)
def insights(
    lead_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> AISuggestionRead:
    return _generate(request, principal, db, lead_id, kind=AISuggestionKind.INSIGHTS)


@router.post(
    "/leads/{lead_id}/reply-draft",
    response_model=AISuggestionRead,
    summary="Generate a follow-up message draft",
    responses=_AI_ERRORS,
)
def reply_draft(
    lead_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    body: Annotated[ReplyDraftRequest | None, Body()] = None,
) -> AISuggestionRead:
    tone = body.tone if body is not None else "professional"
    return _generate(
        request,
        principal,
        db,
        lead_id,
        kind=AISuggestionKind.REPLY_DRAFT,
        tone=tone,
    )


@router.post(
    "/leads/{lead_id}/next-step",
    response_model=AISuggestionRead,
    summary="Generate a next-step suggestion",
    responses=_AI_ERRORS,
)
def next_step(
    lead_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> AISuggestionRead:
    return _generate(request, principal, db, lead_id, kind=AISuggestionKind.NEXT_STEP)


@router.post(
    "/suggestions/{suggestion_id}/apply",
    response_model=AISuggestionApplyResult,
    summary="Apply a stored suggestion",
    responses=_AI_ERRORS,
)
def apply(
    suggestion_id: UUID,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> AISuggestionApplyResult:
    suggestion, lead = ai_service.apply_suggestion(
        db,
        organization_id=principal.organization_id,
        suggestion_id=suggestion_id,
        actor=principal.user,
    )
    return AISuggestionApplyResult(suggestion=suggestion, lead=lead)


@router.post(
    "/suggestions/{suggestion_id}/dismiss",
    status_code=204,
    summary="Dismiss a stored suggestion",
    responses=_AI_ERRORS,
)
def dismiss(
    suggestion_id: UUID,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    ai_service.dismiss_suggestion(
        db,
        organization_id=principal.organization_id,
        suggestion_id=suggestion_id,
    )
    return Response(status_code=204)


__all__ = ["router"]
