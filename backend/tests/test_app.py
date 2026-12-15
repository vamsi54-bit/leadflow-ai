"""Application factory, health endpoints, error envelope, CORS and request ids."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.database.session import get_db


def test_root_endpoint_lists_entry_points(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "LeadFlow AI"
    assert body["docs"] == "/api/docs"
    assert body["health"] == "/health"


def test_health_is_liveness_only(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == "0.1.0"
    assert datetime.fromisoformat(body["time"].replace("Z", "+00:00")).tzinfo is not None


def test_readiness_reports_database_ok(client: TestClient) -> None:
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_readiness_returns_503_envelope_when_database_is_down(app: FastAPI) -> None:
    def broken_factory() -> Session:
        raise RuntimeError("database is down")

    app.state.session_factory = broken_factory

    with TestClient(app) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "service_unavailable"
    assert error["message"] == "The database is temporarily unavailable."
    assert error["request_id"] == response.headers["x-request-id"]


def test_swagger_and_openapi_are_served(client: TestClient) -> None:
    docs = client.get("/api/docs")
    redoc = client.get("/api/redoc")
    schema = client.get("/api/openapi.json").json()

    assert docs.status_code == 200
    assert "text/html" in docs.headers["content-type"]
    assert redoc.status_code == 200
    assert schema["info"]["title"] == "LeadFlow AI API"
    assert schema["info"]["version"] == "0.1.0"
    assert "/health" in schema["paths"]
    assert "/health/ready" in schema["paths"]
    assert schema["paths"]["/health/ready"]["get"]["responses"]["503"][
        "description"
    ] == "The database is unavailable."


def test_unknown_route_uses_the_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["request_id"] == response.headers["x-request-id"]


def test_wrong_method_uses_the_error_envelope(client: TestClient) -> None:
    response = client.post("/health")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"


def test_domain_error_maps_to_status_and_envelope(app: FastAPI) -> None:
    @app.get("/__test/domain-error", include_in_schema=False)
    def domain_error() -> None:
        raise NotFoundError("Lead not found.")

    with TestClient(app) as client:
        response = client.get("/__test/domain-error")

    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["message"] == "Lead not found."


class _Payload(BaseModel):
    name: str
    quantity: int


def test_validation_error_lists_offending_fields(app: FastAPI) -> None:
    @app.post("/__test/validate", include_in_schema=False)
    def validate(payload: _Payload) -> _Payload:
        return payload

    with TestClient(app) as client:
        response = client.post(
            "/__test/validate", json={"name": "Rahul", "quantity": "many"}
        )

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["field"] == "quantity"


def test_unhandled_exception_returns_safe_500(app: FastAPI) -> None:
    @app.get("/__test/boom", include_in_schema=False)
    def boom() -> None:
        raise RuntimeError("secret internal detail")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/__test/boom")

    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "internal_error"
    assert error["message"] == "An unexpected error occurred."
    assert "secret internal detail" not in response.text


def test_request_id_is_echoed(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "abc-123"})

    assert response.headers["x-request-id"] == "abc-123"


def test_invalid_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "not a valid id!"})

    generated = response.headers["x-request-id"]
    assert generated != "not a valid id!"
    assert len(generated) == 36


def test_cors_allows_the_configured_origin(client: TestClient) -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "GET" in response.headers["access-control-allow-methods"]


def test_cors_exposes_request_id_on_actual_responses(client: TestClient) -> None:
    response = client.get("/health", headers={"Origin": "http://localhost:5173"})

    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "x-request-id" in response.headers["access-control-expose-headers"].lower()


def test_cors_does_not_allow_unknown_origins(client: TestClient) -> None:
    response = client.get("/health", headers={"Origin": "http://evil.example"})

    assert "access-control-allow-origin" not in response.headers


def test_db_dependency_is_wired(app: FastAPI) -> None:
    @app.get("/__test/db", include_in_schema=False)
    def db_route(session: Annotated[Session, Depends(get_db)]) -> dict[str, bool]:
        return {"session": isinstance(session, Session)}

    with TestClient(app) as client:
        response = client.get("/__test/db")

    assert response.status_code == 200
    assert response.json() == {"session": True}


def test_security_headers_are_present(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert response.headers["permissions-policy"] == "camera=(), microphone=(), geolocation=()"
    assert response.headers["cross-origin-opener-policy"] == "same-origin"
    assert response.headers["cache-control"] == "no-store"
    # HSTS belongs to production HTTPS only and is not emitted by the test app.
    assert "strict-transport-security" not in response.headers


def test_openapi_tags_are_documented(client: TestClient) -> None:
    schema = client.get("/api/openapi.json").json()
    names = {tag["name"] for tag in schema["tags"]}

    assert {"Health", "Leads", "Follow-ups", "Automations", "AI", "Public", "Internal"} <= names


def test_production_disables_docs_by_default(tmp_path) -> None:
    from app.main import create_app
    from tests.conftest import make_settings

    application = create_app(
        make_settings(
            database_url="postgresql://u:p@localhost:5432/leadflow",
            app_env="production",
            frontend_origin="https://leadflow.pages.dev",
            scheduler_trigger_token="a-very-long-random-scheduler-trigger-token",
        )
    )
    try:
        assert application.docs_url is None
        assert application.redoc_url is None
        assert application.openapi_url is None
    finally:
        application.state.engine.dispose()
