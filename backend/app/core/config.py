"""Application configuration.

One typed ``Settings`` object is the only place environment variables are read.
The repository root ``.env.example`` remains the single documented template;
a local ``backend/.env`` is also honoured when present.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent

# Values that are obvious placeholders. They are fine for local development but
# must never reach a production process.
INSECURE_SECRET_VALUES = {
    "",
    "change-me",
    "changeme",
    "replace-with-a-long-random-string",
    "dev-only-insecure-secret-change-before-production",
}

LOG_LEVELS = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}


class Settings(BaseSettings):
    """Environment-backed settings with secure production defaults."""

    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Runtime
    app_name: str = "LeadFlow AI"
    app_version: str = "0.1.0"
    app_env: Literal["development", "test", "production"] = "development"
    debug: bool = True
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    # Database
    database_url: str = "sqlite:///./data/leadflow.db"
    # Neon/pgbouncer transaction pooling rejects server-side prepared
    # statements. This is auto-enabled for Neon "-pooler" hosts and can be
    # forced for any other transaction-pooling proxy.
    db_disable_prepared_statements: bool = False

    # Reverse proxy handling. This is the number of proxy hops *this
    # application* trusts at the right-hand end of X-Forwarded-For. Render
    # appends the peer address it observed, so a direct Render deployment uses
    # 1. Keep this at 0 for local development or a directly exposed server.
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)

    # Request body ceilings. The API is JSON-only, so these stay small.
    max_request_body_bytes: int = Field(
        default=65_536, ge=1_024, le=10_485_760
    )
    public_max_request_body_bytes: int = Field(
        default=16_384, ge=1_024, le=1_048_576
    )

    # Authentication (used from Phase 5 onward)
    jwt_secret_key: str = "dev-only-insecure-secret-change-before-production"
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(default=60, ge=5, le=1440)
    refresh_token_expire_days: int = Field(default=7, ge=1, le=30)
    password_reset_expire_minutes: int = Field(default=30, ge=5, le=120)

    # Authentication rate limits (per the approved API specification)
    login_rate_limit_attempts: int = Field(default=10, ge=1, le=100)
    register_rate_limit_per_hour: int = Field(default=5, ge=1, le=100)
    password_reset_rate_limit_per_hour: int = Field(default=3, ge=1, le=100)
    authenticated_rate_limit_per_hour: int = Field(default=600, ge=1, le=10_000)

    # Follow-ups and automation execution
    follow_up_min_lead_minutes: int = Field(default=5, ge=0, le=1440)
    automation_max_attempts: int = Field(default=3, ge=1, le=3)

    # Background scheduler. Tests disable this and drive ticks explicitly.
    scheduler_enabled: bool = True
    scheduler_poll_seconds: int = Field(default=60, ge=1, le=3600)
    scheduler_batch_size: int = Field(default=25, ge=1, le=500)
    scheduler_stale_after_minutes: int = Field(default=10, ge=1, le=1440)
    # Shared secret for the authenticated external trigger used by free-tier
    # cron callers when the in-process loop is asleep. Blank disables the route
    # outside production; production requires a strong random value.
    scheduler_trigger_token: str | None = None

    # CORS: one origin or a comma-separated list of exact origins.
    frontend_origin: str = "http://localhost:5173"

    # Swagger/ReDoc/OpenAPI exposure. Defaults to on outside production and
    # off in production unless explicitly enabled with EXPOSE_API_DOCS=true.
    expose_api_docs: bool | None = None

    # Public enquiry form. The IP bucket and the normalised email+phone bucket
    # are consumed atomically, so a caller cannot exhaust one and evade the
    # other.
    enquiry_rate_limit_per_hour: int = Field(default=5, ge=1, le=100)
    enquiry_identifier_rate_limit_per_hour: int = Field(default=3, ge=1, le=100)
    public_form_rate_limit_per_hour: int = Field(default=120, ge=1, le=10_000)

    # Optional email provider — blank means "record intent only".
    email_provider: str | None = None
    brevo_api_key: str | None = None
    brevo_timeout_seconds: float = Field(default=10.0, ge=1.0, le=60.0)
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: str | None = None
    email_from: str | None = None
    # Additive outbound-email caps. All three buckets must have room before a
    # message is handed to a real provider.
    email_rate_limit_per_recipient_per_day: int = Field(default=5, ge=1, le=100)
    email_rate_limit_per_workspace_per_day: int = Field(
        default=200, ge=1, le=10_000
    )
    email_rate_limit_global_per_day: int = Field(default=300, ge=1, le=100_000)

    # Data retention. The scheduler applies these limits; set
    # DATA_RETENTION_ENABLED=false only for a deliberate forensic hold.
    data_retention_enabled: bool = True
    lead_soft_delete_retention_days: int = Field(default=30, ge=1, le=3650)
    session_retention_days: int = Field(default=30, ge=1, le=3650)
    activity_retention_days: int = Field(default=730, ge=30, le=3650)
    notification_retention_days: int = Field(default=365, ge=30, le=3650)
    automation_run_retention_days: int = Field(default=365, ge=30, le=3650)
    ai_suggestion_retention_days: int = Field(default=365, ge=30, le=3650)
    password_reset_token_retention_days: int = Field(default=7, ge=1, le=90)

    # Client-supplied Idempotency-Key replay window.
    idempotency_ttl_hours: int = Field(default=24, ge=1, le=168)

    # Optional AI provider. Generation stays off unless AI_ENABLED=true, a
    # supported provider is selected and its key is present. A blank or invalid
    # configuration is reported honestly; it never crashes the application.
    ai_enabled: bool = False
    ai_provider: str | None = "gemini"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    ai_request_timeout_seconds: float = Field(default=10.0, ge=1.0, le=60.0)
    ai_max_output_tokens: int = Field(default=1024, ge=64, le=8192)
    # Sliding-window AI generation limits. They are additive: a request must
    # fit the per-user, per-workspace and global buckets simultaneously.
    ai_rate_limit_per_user_per_hour: int = Field(default=10, ge=1, le=1000)
    ai_rate_limit_per_workspace_per_day: int = Field(
        default=30, ge=1, le=10_000
    )
    ai_rate_limit_global_per_day: int = Field(default=100, ge=1, le=100_000)

    @field_validator(
        "email_provider",
        "brevo_api_key",
        "smtp_host",
        "smtp_username",
        "smtp_password",
        "email_from",
        "ai_provider",
        "gemini_api_key",
        "scheduler_trigger_token",
        mode="before",
    )
    @classmethod
    def blank_strings_become_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("gemini_model")
    @classmethod
    def validate_gemini_model(cls, value: str) -> str:
        model = value.strip()
        if not model or len(model) > 80:
            raise ValueError("GEMINI_MODEL must be a non-empty model id of at most 80 characters.")
        if any(char.isspace() for char in model) or "/" in model:
            raise ValueError("GEMINI_MODEL must be a plain model id such as gemini-2.5-flash.")
        return model

    @field_validator("log_level")
    @classmethod
    def normalise_log_level(cls, value: str) -> str:
        level = value.strip().upper()
        if level not in LOG_LEVELS:
            raise ValueError(f"LOG_LEVEL must be one of {sorted(LOG_LEVELS)}.")
        return level

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        url = value.strip()
        if not url.startswith(
            ("sqlite://", "sqlite+pysqlite://", "postgresql://", "postgresql+psycopg://")
        ):
            raise ValueError(
                "DATABASE_URL must be a SQLite or PostgreSQL SQLAlchemy URL, "
                "for example sqlite:///./data/leadflow.db or "
                "postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME."
            )
        if url.startswith(("postgresql://", "postgresql+psycopg://")):
            parts = urlsplit(url)
            if not parts.hostname or not parts.path.lstrip("/"):
                raise ValueError(
                    "PostgreSQL DATABASE_URL must include a host and database name."
                )
        return url

    @field_validator("frontend_origin")
    @classmethod
    def validate_frontend_origin(cls, value: str) -> str:
        raw = value.strip()
        if not raw:
            raise ValueError("FRONTEND_ORIGIN must contain at least one origin.")
        origins: list[str] = []
        for entry in raw.split(","):
            candidate = entry.strip().rstrip("/")
            if not candidate:
                raise ValueError("FRONTEND_ORIGIN contains an empty origin.")
            parts = urlsplit(candidate)
            if parts.scheme not in {"http", "https"} or not parts.netloc:
                raise ValueError("FRONTEND_ORIGIN must be an absolute http(s) origin.")
            if "*" in parts.netloc:
                raise ValueError(
                    "FRONTEND_ORIGIN must list exact origins; wildcards are not allowed."
                )
            if parts.username or parts.password:
                raise ValueError("FRONTEND_ORIGIN must not contain credentials.")
            if parts.path not in {"", "/"} or parts.query or parts.fragment:
                raise ValueError(
                    "FRONTEND_ORIGIN must be an origin only, without a path, query or fragment."
                )
            normalized = f"{parts.scheme}://{parts.netloc}"
            if normalized not in origins:
                origins.append(normalized)
        return ",".join(origins)

    @model_validator(mode="after")
    def reject_insecure_production(self) -> Settings:
        if self.app_env == "production":
            if self.debug:
                raise ValueError("DEBUG must be false when APP_ENV=production.")
            if (
                len(self.jwt_secret_key) < 32
                or self.jwt_secret_key.lower() in INSECURE_SECRET_VALUES
            ):
                raise ValueError(
                    "JWT_SECRET_KEY must be a random value of at least 32 characters "
                    "when APP_ENV=production."
                )
            if self.is_sqlite:
                raise ValueError(
                    "DATABASE_URL must be PostgreSQL when APP_ENV=production; "
                    "SQLite is supported for local development and tests only."
                )
            if any(not origin.startswith("https://") for origin in self.frontend_origins):
                raise ValueError(
                    "FRONTEND_ORIGIN must use https:// when APP_ENV=production."
                )
            token = self.scheduler_trigger_token or ""
            if len(token) < 32 or token.lower() in INSECURE_SECRET_VALUES:
                raise ValueError(
                    "SCHEDULER_TRIGGER_TOKEN must be a random value of at least 32 "
                    "characters when APP_ENV=production."
                )
            if self.email_provider is not None:
                if self.email_provider != "brevo":
                    raise ValueError(
                        "EMAIL_PROVIDER must be blank or 'brevo' when "
                        "APP_ENV=production."
                    )
                if not self.brevo_api_key or not self.email_from:
                    raise ValueError(
                        "BREVO_API_KEY and EMAIL_FROM are required when "
                        "EMAIL_PROVIDER=brevo in production."
                    )
        if self.public_max_request_body_bytes > self.max_request_body_bytes:
            raise ValueError(
                "PUBLIC_MAX_REQUEST_BODY_BYTES cannot exceed MAX_REQUEST_BODY_BYTES."
            )
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def frontend_origins(self) -> list[str]:
        return [origin for origin in self.frontend_origin.split(",") if origin]

    @property
    def primary_frontend_origin(self) -> str:
        """The first configured origin, used for links in outbound email."""

        origins = self.frontend_origins
        return origins[0] if origins else "http://localhost:5173"

    @property
    def api_docs_enabled(self) -> bool:
        if self.expose_api_docs is not None:
            return self.expose_api_docs
        return not self.is_production

    @property
    def resolved_database_url(self) -> str:
        """Resolve relative SQLite paths and normalise the PostgreSQL driver.

        SQLite paths are resolved against ``backend/`` so the default URL means
        the same file regardless of the starting directory. PostgreSQL URLs
        using the common ``postgresql://`` form are pinned to the installed
        psycopg 3 driver so Neon/Render connection strings work unchanged.
        """

        if self.database_url.startswith("postgresql://"):
            return "postgresql+psycopg://" + self.database_url[len("postgresql://") :]
        for prefix in ("sqlite:///", "sqlite+pysqlite:///"):
            if not self.database_url.startswith(prefix):
                continue
            raw = self.database_url[len(prefix) :]
            if not raw or raw == ":memory:":
                return self.database_url
            path = Path(raw)
            if path.is_absolute():
                return self.database_url
            resolved = (BACKEND_DIR / path).resolve()
            return f"sqlite:///{resolved.as_posix()}"
        return self.database_url

    @property
    def redacted_database_url(self) -> str:
        """Database URL safe for logs: password and query values are hidden."""

        url = self.resolved_database_url
        if self.is_sqlite:
            return url
        parts = urlsplit(url)
        netloc = parts.netloc
        if "@" in netloc:
            userinfo, host = netloc.rsplit("@", 1)
            username = userinfo.split(":", 1)[0]
            netloc = f"{username}:***@{host}"
        return parts._replace(netloc=netloc, query="").geturl()

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith(("sqlite://", "sqlite+pysqlite://"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings object (cached)."""

    return Settings()