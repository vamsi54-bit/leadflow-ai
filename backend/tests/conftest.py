"""Shared pytest fixtures.

Every test gets its own SQLite file copied from a schema created by the real
Alembic migration, so the ORM models and the migration can never drift apart
without a test failure.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from alembic.config import Config as AlembicConfig
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401  (register every table on Base.metadata)
from alembic import command
from app.core.config import BACKEND_DIR, Settings
from app.database.session import build_engine, build_session_factory
from app.main import create_app


def make_settings(database_url: str | None = None, **overrides: object) -> Settings:
    """Build an isolated Settings object that ignores any developer .env file."""

    values: dict[str, object] = {
        "app_env": "test",
        "debug": False,
        "log_level": "WARNING",
        "jwt_secret_key": "unit-test-secret-key-with-enough-length",
        "frontend_origin": "http://localhost:5173",
        "scheduler_enabled": False,
        "_env_file": None,
    }
    if database_url is not None:
        values["database_url"] = database_url
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def alembic_config(database_url: str) -> AlembicConfig:
    config = AlembicConfig(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def migrated_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("migrated-schema")
    path = directory / "template.db"
    command.upgrade(alembic_config(f"sqlite:///{path.as_posix()}"), "head")
    return path


@dataclass(frozen=True)
class DatabaseHarness:
    settings: Settings
    engine: Engine
    session_factory: sessionmaker[Session]

    def session(self) -> Session:
        return self.session_factory()


@pytest.fixture
def settings() -> Settings:
    return make_settings()


@pytest.fixture
def db(tmp_path: Path, migrated_template: Path) -> Iterator[DatabaseHarness]:
    path = tmp_path / "leadflow.db"
    shutil.copyfile(migrated_template, path)
    settings = make_settings(database_url=f"sqlite:///{path.as_posix()}")
    engine = build_engine(settings)
    factory = build_session_factory(engine)
    harness = DatabaseHarness(settings=settings, engine=engine, session_factory=factory)
    try:
        yield harness
    finally:
        engine.dispose()


@pytest.fixture
def app(tmp_path: Path, migrated_template: Path) -> Iterator[FastAPI]:
    database_path = tmp_path / "app.db"
    shutil.copyfile(migrated_template, database_path)
    application = create_app(
        make_settings(database_url=f"sqlite:///{database_path.as_posix()}")
    )
    try:
        yield application
    finally:
        application.state.engine.dispose()


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@dataclass(frozen=True)
class ApiUser:
    """A registered user plus the tokens needed by API tests."""

    id: str
    name: str
    email: str
    password: str
    organization_id: str
    organization_name: str
    access_token: str
    refresh_token: str

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.access_token}"}


@pytest.fixture
def register_user(client: TestClient) -> Callable[..., ApiUser]:
    def _register(
        *,
        name: str = "Asha Verma",
        email: str = "asha@example.com",
        password: str = "supersecret1",
        organization_name: str = "Verma Academy",
    ) -> ApiUser:
        response = client.post(
            "/api/v1/auth/register",
            json={
                "name": name,
                "email": email,
                "password": password,
                "organization_name": organization_name,
            },
        )
        assert response.status_code == 201, response.text
        body = response.json()
        return ApiUser(
            id=body["user"]["id"],
            name=body["user"]["name"],
            email=body["user"]["email"],
            password=password,
            organization_id=body["user"]["organization"]["id"],
            organization_name=body["user"]["organization"]["name"],
            access_token=body["access_token"],
            refresh_token=body["refresh_token"],
        )

    return _register
