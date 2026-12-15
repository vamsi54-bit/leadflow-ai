"""Automation Center: workflows, run history and notification records."""

from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import Principal, get_active_principal
from app.api.query import parse_csv
from app.automation.providers import get_email_provider
from app.core.config import get_settings
from app.database.session import get_db
from app.models.enums import NotificationStatus, RunStatus
from app.schemas.automation import (
    AutomationRead,
    AutomationRunRead,
    AutomationUpdate,
    NotificationRead,
)
from app.schemas.common import ErrorEnvelope, Page
from app.services import automations as automation_service

router = APIRouter(tags=["Automations"])

_AUTH_ERRORS = {
    401: {"model": ErrorEnvelope, "description": "Authentication required."},
    404: {"model": ErrorEnvelope, "description": "Automation not found in this workspace."},
    429: {"model": ErrorEnvelope, "description": "Too many requests."},
}


@router.get(
    "/automations/email-status",
    summary="Report whether email delivery is configured",
    responses=_AUTH_ERRORS,
)
def email_status(
    principal: Annotated[Principal, Depends(get_active_principal)],
) -> dict[str, bool | str]:
    provider = get_email_provider(get_settings())
    return {
        "enabled": provider.name != "recorded_only",
        "provider": provider.name,
    }


@router.get(
    "/automations",
    response_model=list[AutomationRead],
    summary="List the five workspace workflows",
    responses=_AUTH_ERRORS,
)
def list_automations(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> list[AutomationRead]:
    return automation_service.list_automations(db, principal.organization_id)


@router.get(
    "/automations/{automation_id}/runs",
    response_model=Page[AutomationRunRead],
    summary="List runs for one workflow",
    responses=_AUTH_ERRORS,
)
def list_automation_runs(
    automation_id: UUID,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    status: Annotated[str | None, Query(description="CSV of run statuses")] = None,
    lead_id: Annotated[UUID | None, Query()] = None,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: Annotated[date | None, Query()] = None,
    sort: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[AutomationRunRead]:
    automation_service.get_automation(
        db, principal.organization_id, automation_id
    )
    statuses = parse_csv(
        status, {item.value for item in RunStatus}, field="status"
    )
    return automation_service.list_runs(
        db,
        principal.organization_id,
        automation_id=automation_id,
        statuses=statuses,
        lead_id=lead_id,
        from_=from_,
        to=to,
        sort=sort,
        page=page,
        page_size=page_size,
        timezone_name=principal.user.organization.timezone,
    )


@router.get(
    "/automations/{automation_id}",
    response_model=AutomationRead,
    summary="Read one workflow",
    responses=_AUTH_ERRORS,
)
def get_automation(
    automation_id: UUID,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> AutomationRead:
    automation = automation_service.get_automation(
        db, principal.organization_id, automation_id
    )
    return automation_service.to_automation_read(db, automation)


@router.patch(
    "/automations/{automation_id}",
    response_model=AutomationRead,
    summary="Enable, disable or configure a workflow",
    responses={
        422: {
            "model": ErrorEnvelope,
            "description": "Invalid workflow configuration.",
        },
        **_AUTH_ERRORS,
    },
)
def update_automation(
    automation_id: UUID,
    payload: AutomationUpdate,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> AutomationRead:
    automation = automation_service.get_automation(
        db, principal.organization_id, automation_id
    )
    updated = automation_service.update_automation(db, automation, payload)
    return automation_service.to_automation_read(db, updated)


@router.get(
    "/automation-runs",
    response_model=Page[AutomationRunRead],
    summary="List execution history across workflows",
    responses=_AUTH_ERRORS,
)
def list_runs(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    automation_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query(description="CSV of run statuses")] = None,
    lead_id: Annotated[UUID | None, Query()] = None,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: Annotated[date | None, Query()] = None,
    sort: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[AutomationRunRead]:
    statuses = parse_csv(
        status, {item.value for item in RunStatus}, field="status"
    )
    return automation_service.list_runs(
        db,
        principal.organization_id,
        automation_id=automation_id,
        statuses=statuses,
        lead_id=lead_id,
        from_=from_,
        to=to,
        sort=sort,
        page=page,
        page_size=page_size,
        timezone_name=principal.user.organization.timezone,
    )


@router.get(
    "/notifications",
    response_model=Page[NotificationRead],
    summary="List in-app notification and delivery records",
    responses=_AUTH_ERRORS,
)
def list_notifications(
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    status: Annotated[
        str | None, Query(description="CSV of notification statuses")
    ] = None,
    lead_id: Annotated[UUID | None, Query()] = None,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: Annotated[date | None, Query()] = None,
    sort: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[NotificationRead]:
    statuses = parse_csv(
        status, {item.value for item in NotificationStatus}, field="status"
    )
    return automation_service.list_notifications(
        db,
        principal.organization_id,
        statuses=statuses,
        lead_id=lead_id,
        from_=from_,
        to=to,
        sort=sort,
        page=page,
        page_size=page_size,
        timezone_name=principal.user.organization.timezone,
    )


__all__ = ["router"]
