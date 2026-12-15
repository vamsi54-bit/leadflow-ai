"""Phase 10 PostgreSQL verification: fresh migrations, round-trip and live API smoke.

Requires a dedicated THROWAWAY PostgreSQL database. The script resets the
``public`` schema, runs every Alembic migration up/down/up, then starts a real
Uvicorn process in production mode and exercises health, security headers,
CORS, auth, tenant isolation, public enquiry, dashboard and the authenticated
scheduler trigger.

PowerShell example (local Docker PostgreSQL 17):

    $env:PHASE10_TEST_DATABASE_URL="postgresql://leadflow:leadflow_qa_pw@127.0.0.1:55432/leadflow_phase10?sslmode=disable"
    $env:PHASE10_CONFIRM_RESET="RESET"
    backend\\.venv\\Scripts\\python.exe tests\\phase10_postgresql.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from sqlalchemy import create_engine, inspect, text

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
PYTHON = sys.executable
PORT = int(os.environ.get("PHASE10_PORT", "8034"))
BASE = f"http://127.0.0.1:{PORT}"


def check(label: str, condition: bool, detail: object = "") -> None:
    if not condition:
        print(f"FAIL {label}: {detail}")
        raise SystemExit(1)
    print(f"PASS {label}")


def sqlalchemy_url(raw: str) -> str:
    if raw.startswith("postgresql://"):
        return "postgresql+psycopg://" + raw[len("postgresql://") :]
    return raw


def production_env(database_url: str) -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        {
            "APP_ENV": "production",
            "DEBUG": "false",
            "LOG_LEVEL": "WARNING",
            "DATABASE_URL": database_url,
            "JWT_SECRET_KEY": "phase10-pg-verification-jwt-secret-0123456789abcdef",
            "FRONTEND_ORIGIN": "https://leadflow.pages.dev",
            "SCHEDULER_ENABLED": "true",
            "SCHEDULER_POLL_SECONDS": "60",
            "SCHEDULER_TRIGGER_TOKEN": "phase10-pg-scheduler-token-0123456789abcdef",
            "EXPOSE_API_DOCS": "false",
            "AI_ENABLED": "false",
            "AI_PROVIDER": "gemini",
            "GEMINI_API_KEY": "",
        }
    )
    return env


def run_alembic(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [PYTHON, "-m", "alembic", *args],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
    )
    return result


def wait_healthy(seconds: int = 40) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            if httpx.get(f"{BASE}/health", timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.4)
    raise RuntimeError("Uvicorn did not become healthy")


def main() -> None:
    database_url = os.environ.get("PHASE10_TEST_DATABASE_URL", "").strip()
    if not database_url:
        raise SystemExit("Set PHASE10_TEST_DATABASE_URL to a throwaway PostgreSQL database URL.")
    if os.environ.get("PHASE10_CONFIRM_RESET") != "RESET":
        raise SystemExit("Set PHASE10_CONFIRM_RESET=RESET to allow the public schema reset.")

    parts = urlsplit(database_url)
    print(f"Target: {parts.scheme}://{parts.hostname}:{parts.port}{parts.path}")
    env = production_env(database_url)

    engine = create_engine(sqlalchemy_url(database_url))
    try:
        with engine.begin() as connection:
            connection.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))
    finally:
        engine.dispose()
    check("reset throwaway PostgreSQL schema", True)

    upgrade = run_alembic(env, "upgrade", "head")
    check("alembic upgrade head on PostgreSQL", upgrade.returncode == 0, upgrade.stderr[-800:])
    current = run_alembic(env, "current")
    check(
        "alembic current is 0003 head",
        current.returncode == 0 and "0003_phase8_ai_kinds (head)" in current.stdout,
        current.stdout + current.stderr,
    )
    autogenerate = run_alembic(env, "check")
    check(
        "alembic check reports no drift on PostgreSQL",
        autogenerate.returncode == 0
        and "No new upgrade operations detected"
        in (autogenerate.stdout + autogenerate.stderr),
        autogenerate.stdout + autogenerate.stderr,
    )

    expected_tables = {
        "organizations",
        "users",
        "sessions",
        "password_reset_tokens",
        "leads",
        "lead_notes",
        "follow_ups",
        "activities",
        "automations",
        "automation_runs",
        "notifications",
        "ai_suggestions",
        "rate_limit_events",
    }
    engine = create_engine(sqlalchemy_url(database_url))
    try:
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()
    check("schema has all 13 domain tables", expected_tables <= tables, sorted(tables))

    downgrade = run_alembic(env, "downgrade", "base")
    check("alembic downgrade base on PostgreSQL", downgrade.returncode == 0, downgrade.stderr[-800:])
    engine = create_engine(sqlalchemy_url(database_url))
    try:
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()
    check("downgrade removed domain tables", not (expected_tables & tables), sorted(tables))
    reupgrade = run_alembic(env, "upgrade", "head")
    check("alembic re-upgrade head on PostgreSQL", reupgrade.returncode == 0, reupgrade.stderr[-800:])

    log_path = Path(tempfile.gettempdir()) / "leadflow-phase10-postgresql-server.log"
    with log_path.open("w", encoding="utf-8") as log_file:
        server = subprocess.Popen(
            [
                PYTHON,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(PORT),
                "--proxy-headers",
                "--forwarded-allow-ips=*",
            ],
            cwd=BACKEND,
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
        )
        try:
            wait_healthy()
            run_checks()
        except Exception:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
            print(log_path.read_text(encoding="utf-8", errors="replace")[-2000:])
            raise
        finally:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()

    print("ALL PHASE 10 POSTGRESQL CHECKS PASSED")


def run_checks() -> None:
    with httpx.Client(base_url=BASE, timeout=30) as http:
        health = http.get("/health")
        check("health 200", health.status_code == 200, health.text)
        ready = http.get("/health/ready")
        check(
            "readiness 200 with PostgreSQL",
            ready.status_code == 200 and ready.json() == {"status": "ok", "database": "ok"},
            ready.text,
        )
        check("production hides Swagger", http.get("/api/docs").status_code == 404)
        check("production hides OpenAPI", http.get("/api/openapi.json").status_code == 404)

        headers = health.headers
        check("security nosniff header", headers.get("x-content-type-options") == "nosniff", headers)
        check("security frame header", headers.get("x-frame-options") == "DENY", headers)
        check(
            "security HSTS header in production",
            "max-age=31536000" in headers.get("strict-transport-security", ""),
            headers,
        )
        check("security permissions policy", "camera=()" in headers.get("permissions-policy", ""))
        api_response = http.get("/api/v1/auth/me")
        check("API responses are no-store", api_response.headers.get("cache-control") == "no-store")
        check(
            "API 401 still carries security headers",
            api_response.status_code == 401
            and api_response.headers.get("x-content-type-options") == "nosniff",
            api_response.text,
        )

        cors = http.get(
            "/health", headers={"Origin": "https://leadflow.pages.dev"}
        )
        check(
            "CORS allows the configured HTTPS origin",
            cors.headers.get("access-control-allow-origin") == "https://leadflow.pages.dev",
            cors.headers,
        )
        check(
            "CORS never allows credentials",
            "access-control-allow-credentials" not in cors.headers,
            cors.headers,
        )
        evil = http.get("/health", headers={"Origin": "https://evil.example"})
        check(
            "CORS rejects unknown origin",
            "access-control-allow-origin" not in evil.headers,
            evil.headers,
        )
        preflight = http.options(
            "/api/v1/auth/login",
            headers={
                "Origin": "https://leadflow.pages.dev",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,authorization",
            },
        )
        check(
            "CORS preflight succeeds",
            preflight.status_code == 200
            and preflight.headers.get("access-control-allow-origin") == "https://leadflow.pages.dev",
            preflight.text,
        )

        register = http.post(
            "/api/v1/auth/register",
            json={
                "name": "PG Owner",
                "email": "pg-owner@example.com",
                "password": "supersecret1",
                "organization_name": "PG Academy",
            },
        )
        check("PostgreSQL register 201", register.status_code == 201, register.text)
        session = register.json()
        auth = {"Authorization": f"Bearer {session['access_token']}"}
        org = session["user"]["organization"]

        login = http.post(
            "/api/v1/auth/login",
            json={"email": "pg-owner@example.com", "password": "supersecret1"},
        )
        check("PostgreSQL login 200", login.status_code == 200, login.text)
        login_session = login.json()
        rotated = http.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": login_session["refresh_token"]},
        )
        check("PostgreSQL refresh rotation 200", rotated.status_code == 200, rotated.text)
        reused = http.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": login_session["refresh_token"]},
        )
        check(
            "PostgreSQL refresh reuse rejected",
            reused.status_code == 401 and reused.json()["error"]["code"] == "token_reused",
            reused.text,
        )
        rotated_auth = {"Authorization": f"Bearer {rotated.json()['access_token']}"}

        me = http.get("/api/v1/auth/me", headers=auth)
        check("PostgreSQL /auth/me 200", me.status_code == 200, me.text)
        owner_id = me.json()["id"]

        lead = http.post(
            "/api/v1/leads",
            headers=auth,
            json={
                "name": "Riya PG",
                "email": "riya.pg@example.com",
                "phone": "+919876501099",
                "course_interest": "JEE",
                "preferred_contact_method": "whatsapp",
                "source": "referral",
                "priority": "high",
                "owner_id": owner_id,
            },
        )
        check("PostgreSQL create lead 201", lead.status_code == 201, lead.text)
        lead_id = lead.json()["id"]

        note = http.post(
            f"/api/v1/leads/{lead_id}/notes",
            headers=auth,
            json={"body": "PostgreSQL smoke note"},
        )
        check("PostgreSQL create note 201", note.status_code == 201, note.text)
        upload = http.get(f"/api/v1/leads/{lead_id}/activity", headers=auth)
        check("PostgreSQL activity 200", upload.status_code == 200, upload.text)

        form = http.get(f"/api/v1/public/forms/{org['public_form_key']}")
        check("PostgreSQL public form lookup 200", form.status_code == 200, form.text)
        enquiry = http.post(
            f"/api/v1/public/forms/{org['public_form_key']}/enquiries",
            json={
                "name": "Public PG Lead",
                "email": "public.pg@example.com",
                "phone": "+919876501098",
                "course_interest": "NEET",
                "preferred_contact_method": "whatsapp",
                "message": "PostgreSQL public enquiry",
                "honeypot": "",
            },
        )
        check(
            "PostgreSQL public enquiry 201",
            enquiry.status_code == 201 and enquiry.json()["reference"].startswith("LF-"),
            enquiry.text,
        )

        summary = http.get(
            "/api/v1/dashboard/summary", headers=auth, params={"days": 7}
        )
        check("PostgreSQL dashboard summary 200", summary.status_code == 200, summary.text)
        today = datetime.now(UTC).date()
        analytics = http.get(
            "/api/v1/analytics/overview",
            headers=auth,
            params={"from": str(today - timedelta(days=7)), "to": str(today)},
        )
        check("PostgreSQL analytics overview 200", analytics.status_code == 200, analytics.text)

        second_register = http.post(
            "/api/v1/auth/register",
            json={
                "name": "Other PG Owner",
                "email": "pg-other@example.com",
                "password": "supersecret1",
                "organization_name": "Other PG Academy",
            },
        )
        check("PostgreSQL second workspace register 201", second_register.status_code == 201)
        other_auth = {
            "Authorization": f"Bearer {second_register.json()['access_token']}"
        }
        cross = http.get(f"/api/v1/leads/{lead_id}", headers=other_auth)
        check("PostgreSQL cross-workspace probe 404", cross.status_code == 404, cross.text)

        trigger_url = "/api/v1/internal/scheduler/tick"
        missing = http.post(trigger_url)
        wrong = http.post(trigger_url, headers={"X-Scheduler-Token": "wrong-token"})
        check(
            "scheduler trigger rejects missing/wrong token",
            missing.status_code == 401 and wrong.status_code == 401,
            f"{missing.status_code} {wrong.status_code}",
        )
        token = "phase10-pg-scheduler-token-0123456789abcdef"
        first = http.post(trigger_url, headers={"X-Scheduler-Token": token})
        check(
            "scheduler trigger executes queued runs",
            first.status_code == 200
            and first.json()["execution"]["selected"] >= 2
            and first.json()["execution"]["succeeded"] >= 2
            and first.json()["execution"]["failed"] == 0,
            first.text,
        )
        second = http.post(trigger_url, headers={"X-Scheduler-Token": token})
        check(
            "scheduler trigger replay is idempotent",
            second.status_code == 200 and second.json()["execution"]["selected"] == 0,
            second.text,
        )

        logged_out = http.post(
            "/api/v1/auth/logout",
            headers=auth,
            json={"refresh_token": session["refresh_token"]},
        )
        check("PostgreSQL logout 204", logged_out.status_code == 204, logged_out.text)
        revoked = http.get("/api/v1/auth/me", headers=auth)
        check("PostgreSQL revoked token rejected", revoked.status_code == 401, revoked.text)
        check(
            "reuse detection revoked only its own family",
            http.get("/api/v1/auth/me", headers=rotated_auth).status_code == 401,
        )

        # Keep the registered data available for the backup/restore drill.
        check(
            "final org id available for backup drill",
            bool(org["id"]) and bool(lead_id),
        )


if __name__ == "__main__":
    main()
