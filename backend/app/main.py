"""LeadFlow AI FastAPI application factory."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.api.routes.health import router as health_router
from app.automation.scheduler import AutomationScheduler
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import (
    BodySizeLimitMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.database.initialization import (
    missing_tables,
    verify_database_connection,
)
from app.database.session import build_engine, build_session_factory

logger = logging.getLogger(__name__)

OPENAPI_TAGS = [
    {"name": "Health", "description": "Liveness and database readiness."},
    {"name": "Auth", "description": "Registration, login, refresh and password reset."},
    {"name": "Organizations", "description": "Workspace profile and public form settings."},
    {"name": "Leads", "description": "Lead pipeline, notes and activity."},
    {"name": "Follow-ups", "description": "Scheduled commitments and their lifecycle."},
    {"name": "Automations", "description": "Workflow configuration, runs and notifications."},
    {"name": "Dashboard", "description": "Headline metrics and recent workspace activity."},
    {"name": "Analytics", "description": "Date-ranged trends, breakdowns and funnel metrics."},
    {"name": "AI", "description": "Optional, review-first suggestions."},
    {"name": "Public", "description": "Unauthenticated enquiry form endpoints."},
    {"name": "Demo", "description": "Demo workspace reset."},
    {"name": "Meta", "description": "Bootstrap enum and owner lists."},
    {
        "name": "Internal",
        "description": "Authenticated scheduler trigger for external free-tier cron callers.",
    },
]


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application.

    Passing settings in is what makes tests hermetic: no test reads the
    developer's ``.env`` or writes to the development SQLite file.
    """

    resolved = settings or get_settings()
    configure_logging(resolved.log_level)

    engine = build_engine(resolved)
    session_factory = build_session_factory(engine)
    scheduler = AutomationScheduler(session_factory, resolved)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        logger.info(
            "Starting %s %s env=%s database=%s docs=%s",
            resolved.app_name,
            resolved.app_version,
            resolved.app_env,
            resolved.redacted_database_url,
            "on" if resolved.api_docs_enabled else "off",
        )
        verify_database_connection(session_factory)
        missing = missing_tables(engine)
        if missing:
            logger.warning(
                "Database schema is missing %s table(s). Run: alembic upgrade head",
                len(missing),
            )
        await scheduler.start()
        try:
            yield
        finally:
            await scheduler.stop()
            engine.dispose()
            logger.info("Stopped %s", resolved.app_name)

    app = FastAPI(
        title=f"{resolved.app_name} API",
        version=resolved.app_version,
        description=(
            "Lead management and automation API for coaching institutes. "
            "Includes follow-up scheduling, the workflow automation engine, "
            "notification records and an in-process scheduler. Email delivery "
            "uses the configured provider, or records intent only when none is "
            "configured."
        ),
        docs_url="/api/docs" if resolved.api_docs_enabled else None,
        redoc_url="/api/redoc" if resolved.api_docs_enabled else None,
        openapi_url="/api/openapi.json" if resolved.api_docs_enabled else None,
        openapi_tags=OPENAPI_TAGS,
        lifespan=lifespan,
    )

    app.state.settings = resolved
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.scheduler = scheduler
    # Tests (and only tests) inject a deterministic provider here. In every
    # real environment the service builds the provider from Settings.
    app.state.ai_provider = None

    # CORS is added first so the request-context middleware wraps it and every
    # response, including preflights, carries X-Request-ID.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.frontend_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Accept",
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "X-Request-ID",
        ],
        expose_headers=[
            "Idempotent-Replay",
            "Retry-After",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset",
            "X-Request-ID",
        ],
        max_age=600,
    )
    # Body ceilings sit inside the context/security middleware so a 413 still
    # carries X-Request-ID and the hardening headers.
    app.add_middleware(
        BodySizeLimitMiddleware,
        default_limit=resolved.max_request_body_bytes,
        public_limit=resolved.public_max_request_body_bytes,
        public_prefix=f"{resolved.api_v1_prefix}/public/",
    )
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(SecurityHeadersMiddleware, hsts=resolved.is_production)

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(api_router, prefix=resolved.api_v1_prefix)

    @app.get("/", include_in_schema=False)
    def root() -> dict[str, str | None]:
        return {
            "name": resolved.app_name,
            "version": resolved.app_version,
            "docs": "/api/docs" if resolved.api_docs_enabled else None,
            "health": "/health",
        }

    return app


app = create_app()
