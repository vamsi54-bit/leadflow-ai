"""Settings validation and secure defaults."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import BACKEND_DIR, Settings


def test_development_defaults_are_usable() -> None:
    settings = Settings(_env_file=None)

    assert settings.app_env == "development"
    assert settings.debug is True
    assert settings.api_v1_prefix == "/api/v1"
    assert settings.database_url == "sqlite:///./data/leadflow.db"
    assert settings.enquiry_rate_limit_per_hour == 5
    assert settings.ai_rate_limit_per_user_per_hour == 10
    assert settings.ai_rate_limit_per_workspace_per_day == 30
    assert settings.ai_rate_limit_global_per_day == 100
    assert settings.jwt_algorithm == "HS256"
    assert settings.is_sqlite
    assert not settings.is_production


def test_relative_sqlite_path_resolves_next_to_backend() -> None:
    settings = Settings(_env_file=None, database_url="sqlite:///./data/leadflow.db")
    expected = (BACKEND_DIR / "data" / "leadflow.db").as_posix()

    assert settings.resolved_database_url == f"sqlite:///{expected}"


def test_absolute_sqlite_path_is_untouched(tmp_path: Path) -> None:
    db_path = tmp_path / "leadflow.db"
    url = f"sqlite:///{db_path.as_posix()}"
    settings = Settings(_env_file=None, database_url=url)

    assert settings.resolved_database_url == url


def test_memory_database_is_untouched() -> None:
    settings = Settings(_env_file=None, database_url="sqlite:///:memory:")

    assert settings.resolved_database_url == "sqlite:///:memory:"


def test_postgresql_url_is_accepted_and_not_rewritten() -> None:
    url = "postgresql+psycopg://user:pass@localhost:5432/leadflow"
    settings = Settings(_env_file=None, database_url=url)

    assert settings.resolved_database_url == url
    assert not settings.is_sqlite


def test_plain_postgresql_url_is_pinned_to_psycopg() -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql://user:pass@db.example.com:5432/leadflow?sslmode=require",
    )

    assert settings.resolved_database_url.startswith("postgresql+psycopg://")
    assert not settings.is_sqlite


def test_postgresql_driver_psycopg2_is_rejected() -> None:
    with pytest.raises(ValidationError, match="DATABASE_URL"):
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg2://user:pass@localhost:5432/leadflow",
        )


def test_postgresql_url_requires_host_and_database() -> None:
    with pytest.raises(ValidationError, match="DATABASE_URL"):
        Settings(_env_file=None, database_url="postgresql:///leadflow")


def test_redacted_database_url_hides_password_and_query() -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql://user:super-secret@db.example.com:5432/leadflow?sslmode=require",
    )

    redacted = settings.redacted_database_url

    assert "super-secret" not in redacted
    assert "sslmode" not in redacted
    assert redacted == "postgresql+psycopg://user:***@db.example.com:5432/leadflow"


def test_sqlite_url_is_unchanged_when_redacted() -> None:
    settings = Settings(_env_file=None, database_url="sqlite:///./data/leadflow.db")

    assert settings.redacted_database_url == settings.resolved_database_url


def test_unsupported_database_url_is_rejected() -> None:
    with pytest.raises(ValidationError, match="DATABASE_URL"):
        Settings(_env_file=None, database_url="mysql://localhost/leadflow")


def test_production_rejects_the_default_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        Settings(_env_file=None, app_env="production", debug=False)


def test_production_rejects_short_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        Settings(_env_file=None, app_env="production", debug=False, jwt_secret_key="short")


def test_production_rejects_debug_mode() -> None:
    with pytest.raises(ValidationError, match="DEBUG"):
        Settings(
            _env_file=None,
            app_env="production",
            debug=True,
            jwt_secret_key="x" * 48,
        )


def _production_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "app_env": "production",
        "debug": False,
        "jwt_secret_key": "a-very-long-random-production-secret-value",
        "database_url": "postgresql://user:pass@db.example.com:5432/leadflow?sslmode=require",
        "frontend_origin": "https://leadflow.pages.dev",
        "scheduler_trigger_token": "a-very-long-random-scheduler-trigger-token",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_production_accepts_strong_secret_and_debug_off() -> None:
    settings = _production_settings()

    assert settings.is_production
    assert settings.api_docs_enabled is False
    assert settings.frontend_origins == ["https://leadflow.pages.dev"]
    assert settings.scheduler_trigger_token is not None


def test_production_rejects_sqlite_database() -> None:
    with pytest.raises(ValidationError, match="PostgreSQL"):
        _production_settings(database_url="sqlite:///./data/leadflow.db")


def test_production_rejects_http_frontend_origin() -> None:
    with pytest.raises(ValidationError, match="https"):
        _production_settings(frontend_origin="http://leadflow.pages.dev")


def test_production_rejects_missing_scheduler_trigger_token() -> None:
    with pytest.raises(ValidationError, match="SCHEDULER_TRIGGER_TOKEN"):
        _production_settings(scheduler_trigger_token="")

    with pytest.raises(ValidationError, match="SCHEDULER_TRIGGER_TOKEN"):
        _production_settings(scheduler_trigger_token="short")


def test_multiple_frontend_origins_are_normalised_and_deduplicated() -> None:
    settings = Settings(
        _env_file=None,
        frontend_origin=(
            "https://leadflow.pages.dev/, https://leadflow.pages.dev, "
            "https://preview.leadflow.pages.dev"
        ),
    )

    assert settings.frontend_origins == [
        "https://leadflow.pages.dev",
        "https://preview.leadflow.pages.dev",
    ]


@pytest.mark.parametrize(
    "origin",
    ["*", "https://*.pages.dev", "https://user:pass@example.com"],
)
def test_wildcard_and_credentialed_origins_are_rejected(origin: str) -> None:
    with pytest.raises(ValidationError, match="FRONTEND_ORIGIN"):
        Settings(_env_file=None, frontend_origin=origin)


def test_api_docs_can_be_enabled_explicitly() -> None:
    settings = _production_settings(expose_api_docs=True)

    assert settings.api_docs_enabled is True


def test_blank_scheduler_trigger_token_becomes_none() -> None:
    settings = Settings(_env_file=None, scheduler_trigger_token="   ")

    assert settings.scheduler_trigger_token is None


def test_log_level_is_normalised() -> None:
    settings = Settings(_env_file=None, log_level=" debug ")

    assert settings.log_level == "DEBUG"


def test_invalid_log_level_is_rejected() -> None:
    with pytest.raises(ValidationError, match="LOG_LEVEL"):
        Settings(_env_file=None, log_level="verbose")


def test_frontend_origin_is_normalised() -> None:
    settings = Settings(_env_file=None, frontend_origin="http://localhost:5173/")

    assert settings.frontend_origin == "http://localhost:5173"


@pytest.mark.parametrize(
    "origin",
    ["localhost:5173", "ftp://example.com", "http://example.com/app", "http://"],
)
def test_invalid_frontend_origin_is_rejected(origin: str) -> None:
    with pytest.raises(ValidationError, match="FRONTEND_ORIGIN"):
        Settings(_env_file=None, frontend_origin=origin)


def test_blank_optional_provider_settings_become_none() -> None:
    settings = Settings(
        _env_file=None,
        email_provider="   ",
        smtp_host="",
        ai_provider="",
        gemini_api_key="",
    )

    assert settings.email_provider is None
    assert settings.smtp_host is None
    assert settings.ai_provider is None
    assert settings.gemini_api_key is None


def test_access_token_lifetime_is_bounded() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, access_token_expire_minutes=1)

    with pytest.raises(ValidationError):
        Settings(_env_file=None, access_token_expire_minutes=5000)


def test_ai_rate_limits_are_configurable() -> None:
    settings = Settings(
        _env_file=None,
        ai_rate_limit_per_user_per_hour=7,
        ai_rate_limit_per_workspace_per_day=20,
        ai_rate_limit_global_per_day=80,
    )

    assert settings.ai_rate_limit_per_user_per_hour == 7
    assert settings.ai_rate_limit_per_workspace_per_day == 20
    assert settings.ai_rate_limit_global_per_day == 80


@pytest.mark.parametrize(
    "field",
    [
        "ai_rate_limit_per_user_per_hour",
        "ai_rate_limit_per_workspace_per_day",
        "ai_rate_limit_global_per_day",
    ],
)
def test_ai_rate_limits_must_be_positive(field: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{field: 0})
