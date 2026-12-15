"""Authentication endpoints."""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import (
    Principal,
    client_ip,
    client_user_agent,
    enforce_rate_limit,
    get_active_principal,
)
from app.core.rate_limit import RateLimiter
from app.database.session import get_db
from app.schemas.auth import (
    AuthSessionResponse,
    AuthUser,
    LoginRequest,
    LogoutRequest,
    PasswordForgotRequest,
    PasswordResetRequest,
    ProfileUpdate,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
)
from app.schemas.common import ErrorEnvelope, MessageResponse
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["Auth"])

_AUTH_ERRORS = {
    401: {"model": ErrorEnvelope, "description": "Missing, invalid or expired token."},
    429: {"model": ErrorEnvelope, "description": "Too many requests."},
}


def _session_response(
    user: auth_service.User, tokens: auth_service.IssuedTokens
) -> AuthSessionResponse:
    return AuthSessionResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        token_type="bearer",
        expires_in=tokens.expires_in,
        user=auth_service.to_auth_user(user),
    )


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=201,
    summary="Create a workspace and its owner",
    responses={
        409: {"model": ErrorEnvelope, "description": "Email already registered."},
        429: {"model": ErrorEnvelope, "description": "Too many registrations."},
    },
)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> AuthSessionResponse:
    settings = request.app.state.settings
    ip = client_ip(request)
    enforce_rate_limit(
        request,
        bucket=f"auth:register:{RateLimiter.hash_identifier(ip)}",
        limit=settings.register_rate_limit_per_hour,
        window=timedelta(hours=1),
    )
    user, tokens = auth_service.register(
        db,
        payload,
        settings,
        ip_address=ip,
        user_agent=client_user_agent(request),
    )
    return _session_response(user, tokens)


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    summary="Exchange email and password for tokens",
    responses={
        **_AUTH_ERRORS,
        403: {"model": ErrorEnvelope, "description": "Account disabled."},
    },
)
def login(
    payload: LoginRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> AuthSessionResponse:
    settings = request.app.state.settings
    ip = client_ip(request)
    enforce_rate_limit(
        request,
        bucket=(
            "auth:login:"
            f"{RateLimiter.hash_identifier(ip)}:"
            f"{RateLimiter.hash_identifier(str(payload.email))}"
        ),
        limit=settings.login_rate_limit_attempts,
        window=timedelta(minutes=15),
    )
    user, tokens = auth_service.login(
        db,
        str(payload.email),
        payload.password,
        settings,
        ip_address=ip,
        user_agent=client_user_agent(request),
    )
    return _session_response(user, tokens)


@router.post(
    "/refresh",
    response_model=TokenPair,
    summary="Rotate a refresh token",
    responses=_AUTH_ERRORS,
)
def refresh(
    payload: RefreshRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> TokenPair:
    settings = request.app.state.settings
    ip = client_ip(request)
    session = auth_service.find_refresh_session(db, payload.refresh_token)
    bucket = (
        f"auth:refresh:{session.family_id}"
        if session is not None
        else f"auth:refresh:{RateLimiter.hash_identifier(ip)}"
    )
    enforce_rate_limit(
        request,
        bucket=bucket,
        limit=60,
        window=timedelta(hours=1),
    )
    return auth_service.refresh(
        db,
        payload.refresh_token,
        settings,
        ip_address=ip,
        user_agent=client_user_agent(request),
    )


@router.post(
    "/logout",
    status_code=204,
    summary="Revoke the current session",
    responses=_AUTH_ERRORS,
)
def logout(
    request: Request,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
    payload: LogoutRequest | None = None,
) -> Response:
    auth_service.logout(db, principal.user, principal.session_id, payload)
    return Response(status_code=204)


@router.get(
    "/me",
    response_model=AuthUser,
    summary="Return the authenticated user",
    responses=_AUTH_ERRORS,
)
def me(
    principal: Annotated[Principal, Depends(get_active_principal)],
) -> AuthUser:
    return auth_service.to_auth_user(principal.user)


@router.patch(
    "/me",
    response_model=AuthUser,
    summary="Update the authenticated user's profile",
    responses=_AUTH_ERRORS,
)
def update_me(
    payload: ProfileUpdate,
    principal: Annotated[Principal, Depends(get_active_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> AuthUser:
    user = auth_service.update_profile(db, principal.user, payload)
    return auth_service.to_auth_user(user)


@router.post(
    "/password/forgot",
    response_model=MessageResponse,
    status_code=202,
    summary="Request a password-reset link",
    responses={429: {"model": ErrorEnvelope, "description": "Too many requests."}},
)
def forgot_password(
    payload: PasswordForgotRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    settings = request.app.state.settings
    enforce_rate_limit(
        request,
        bucket=(
            "auth:forgot:"
            f"{RateLimiter.hash_identifier(str(payload.email))}"
        ),
        limit=settings.password_reset_rate_limit_per_hour,
        window=timedelta(hours=1),
    )
    auth_service.request_password_reset(db, str(payload.email), settings)
    return MessageResponse(
        message="If that account exists, a reset link has been sent."
    )


@router.post(
    "/password/reset",
    status_code=204,
    summary="Complete a password reset",
    responses={
        422: {"model": ErrorEnvelope, "description": "Invalid or expired reset token."},
    },
)
def reset_password(
    payload: PasswordResetRequest,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    auth_service.reset_password(db, payload.token, payload.password)
    return Response(status_code=204)


__all__ = ["router"]
