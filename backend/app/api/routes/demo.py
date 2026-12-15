"""Demo-only workspace reset."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import Principal, require_owner
from app.database.session import get_db
from app.schemas.common import ErrorEnvelope
from app.schemas.demo import DemoResetResult
from app.services import demo as demo_service

router = APIRouter(prefix="/demo", tags=["Demo"])


@router.post(
    "/reset",
    response_model=DemoResetResult,
    summary="Clear the demo workspace",
    responses={
        401: {"model": ErrorEnvelope, "description": "Authentication required."},
        403: {"model": ErrorEnvelope, "description": "Demo workspace owner required."},
        429: {"model": ErrorEnvelope, "description": "Too many requests."},
    },
)
def reset_demo(
    principal: Annotated[Principal, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
) -> DemoResetResult:
    return demo_service.reset(db, principal.organization_id)


__all__ = ["router"]
