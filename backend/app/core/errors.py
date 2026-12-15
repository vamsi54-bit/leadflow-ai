"""Domain exceptions and the single API error envelope.

Every failure leaves the API in this shape:

    {"error": {"code", "message", "details", "request_id"}}

Routes raise domain errors; services never build HTTP responses.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_request_id

logger = logging.getLogger(__name__)


class DomainError(Exception):
    """Base class for expected, user-safe failures."""

    status_code = 500
    code = "internal_error"
    message = "An unexpected error occurred."

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: Sequence[dict[str, Any]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message or self.message)
        self.message = message or self.message
        self.code = code or self.code
        self.status_code = status_code or self.status_code
        self.details = list(details) if details else None
        self.headers = headers


class BadRequestError(DomainError):
    status_code = 400
    code = "bad_request"
    message = "The request could not be processed."


class UnauthorizedError(DomainError):
    status_code = 401
    code = "unauthorized"
    message = "Authentication is required."


class InvalidCredentialsError(UnauthorizedError):
    code = "invalid_credentials"
    message = "Email or password is incorrect."


class TokenExpiredError(UnauthorizedError):
    code = "token_expired"
    message = "The access token has expired."


class TokenReusedError(UnauthorizedError):
    code = "token_reused"
    message = "This refresh token has already been used."


class ForbiddenError(DomainError):
    status_code = 403
    code = "forbidden"
    message = "You do not have permission to perform this action."


class AccountDisabledError(ForbiddenError):
    message = "Account is disabled."


class NotFoundError(DomainError):
    status_code = 404
    code = "not_found"
    message = "The requested resource was not found."


class ConflictError(DomainError):
    status_code = 409
    code = "conflict"
    message = "The request conflicts with the current state."


class InvalidTransitionError(ConflictError):
    code = "invalid_transition"
    message = "That status change is not allowed."


class DuplicatePendingFollowUpError(ConflictError):
    code = "duplicate_pending_follow_up"
    message = "A pending follow-up already exists for this lead."


class FieldValidationError(DomainError):
    """A field-level 422 raised by a service, not by Pydantic."""

    status_code = 422
    code = "validation_error"
    message = "Request body is invalid."

    def __init__(
        self,
        message: str | None = None,
        *,
        details: Sequence[dict[str, Any]],
    ) -> None:
        super().__init__(message or self.message, details=details)


class InvalidResetTokenError(FieldValidationError):
    message = "Request body is invalid."

    def __init__(self) -> None:
        super().__init__(
            details=[
                {
                    "field": "token",
                    "issue": "This reset link is invalid or has expired.",
                    "type": "value_error",
                }
            ]
        )


class UnsupportedFilterError(DomainError):
    status_code = 422
    code = "unsupported_filter"
    message = "The requested filter value is not supported."


class RateLimitedError(DomainError):
    status_code = 429
    code = "rate_limited"
    message = "Too many requests. Try again shortly."

    def __init__(
        self,
        message: str | None = None,
        *,
        retry_after: int,
        limit: int | None = None,
        remaining: int | None = None,
        reset_at: str | None = None,
    ) -> None:
        headers = {"Retry-After": str(max(1, retry_after))}
        if limit is not None:
            headers["X-RateLimit-Limit"] = str(limit)
        if remaining is not None:
            headers["X-RateLimit-Remaining"] = str(max(0, remaining))
        if reset_at is not None:
            headers["X-RateLimit-Reset"] = reset_at
        super().__init__(message, headers=headers)


class ServiceUnavailableError(DomainError):
    status_code = 503
    code = "service_unavailable"
    message = "The service is temporarily unavailable."


class DatabaseUnavailableError(ServiceUnavailableError):
    message = "The database is temporarily unavailable."


class AIUnavailableError(DomainError):
    status_code = 503
    code = "ai_unavailable"
    message = "AI features are not configured."


class AIQuotaExceededError(DomainError):
    status_code = 429
    code = "ai_quota_exceeded"
    message = "The AI provider's quota is exhausted. Try again later."

    def __init__(
        self, message: str | None = None, *, retry_after: int | None = None
    ) -> None:
        headers = {"Retry-After": str(max(1, retry_after))} if retry_after else None
        super().__init__(message, headers=headers)


class AIInvalidResponseError(DomainError):
    status_code = 502
    code = "ai_invalid_response"
    message = "The AI provider returned a response that could not be used."


class AITimeoutError(DomainError):
    status_code = 504
    code = "ai_timeout"
    message = "The AI provider took too long to respond. Try again."


class AIProviderError(DomainError):
    status_code = 503
    code = "ai_provider_error"
    message = "The AI provider is temporarily unavailable. Try again later."


def _request_id(request: Request) -> str:
    value = getattr(request.state, "request_id", None)
    return value or get_request_id()


def error_payload(
    *,
    code: str,
    message: str,
    request_id: str,
    details: Sequence[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"code": code, "message": message, "request_id": request_id}
    if details:
        body["details"] = list(details)
    return {"error": body}


def _response(
    request: Request,
    *,
    status_code: int,
    code: str,
    message: str,
    details: Sequence[dict[str, Any]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=error_payload(
            code=code,
            message=message,
            request_id=_request_id(request),
            details=details,
        ),
        headers=headers,
    )


_CODES_BY_STATUS = {
    400: ("bad_request", "The request could not be processed."),
    401: ("unauthorized", "Authentication is required."),
    403: ("forbidden", "You do not have permission to perform this action."),
    404: ("not_found", "The requested resource was not found."),
    405: ("method_not_allowed", "That method is not allowed for this endpoint."),
    409: ("conflict", "The request conflicts with the current state."),
    413: ("payload_too_large", "The request body is too large."),
    415: ("unsupported_media_type", "Use application/json for this request."),
    422: ("validation_error", "Request body is invalid."),
    429: ("rate_limited", "Too many requests. Try again shortly."),
    503: ("service_unavailable", "The service is temporarily unavailable."),
}


async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    if exc.status_code >= 500:
        logger.error("%s: %s", exc.code, exc.message)
    return _response(
        request,
        status_code=exc.status_code,
        code=exc.code,
        message=exc.message,
        details=exc.details,
        headers=exc.headers,
    )


async def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    details: list[dict[str, Any]] = []
    for error in exc.errors():
        location = [str(part) for part in error.get("loc", ()) if part != "body"]
        details.append(
            {
                "field": ".".join(location) or "request",
                "issue": error.get("msg", "Invalid value."),
                "type": error.get("type", "value_error"),
            }
        )
    return _response(
        request,
        status_code=422,
        code="validation_error",
        message="Request body is invalid.",
        details=details,
    )


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    code, default_message = _CODES_BY_STATUS.get(
        exc.status_code, ("request_failed", "The request could not be completed.")
    )
    message = exc.detail if isinstance(exc.detail, str) and exc.detail else default_message
    return _response(
        request,
        status_code=exc.status_code,
        code=code,
        message=message,
        headers=dict(exc.headers or {}),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # The stack trace belongs in the server log, never in the response body.
    logger.exception(
        "Unhandled error method=%s path=%s", request.method, request.url.path
    )
    return _response(
        request,
        status_code=500,
        code="internal_error",
        message="An unexpected error occurred.",
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, domain_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)
