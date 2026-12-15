"""Phase 9 end-to-end QA pass: real Uvicorn, isolated SQLite, no external calls.

Run with the backend virtual environment, from the repository root:

    backend\\.venv\\Scripts\\python.exe tests\\phase9_e2e.py

Covers the browser's API flow (register -> login -> lead -> note -> follow-up ->
automation delivery -> dashboard -> analytics -> public enquiry -> AI -> logout),
cross-workspace isolation, failure injection (database down), and the honest AI
unavailable state. No Gemini key is used.
"""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
VENV = BACKEND / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
ALEMBIC = VENV / ("Scripts/alembic.exe" if os.name == "nt" else "bin/alembic")
TMP = Path(tempfile.gettempdir()) / "leadflow-phase9-qa"
DB = TMP / "leadflow.db"
PORT = 8031
BASE = f"http://127.0.0.1:{PORT}"
API = f"{BASE}/api/v1"

FAIL_PORT = 8032
FAIL_BASE = f"http://127.0.0.1:{FAIL_PORT}"

checks: list[str] = []
started = time.time()


def check(label: str, condition: bool, detail: object = "") -> None:
    if not condition:
        print(f"FAIL {label}: {detail}")
        raise SystemExit(1)
    checks.append(label)


def wait_healthy(base: str, seconds: int = 30) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            if httpx.get(f"{base}/health", timeout=1).status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.3)
    raise RuntimeError(f"server at {base} did not become healthy")


def start_server(port: int, env: dict[str, str]) -> subprocess.Popen:
    return subprocess.Popen(
        [
            str(BACKEND / ".venv" / "Scripts" / "python.exe"),
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=BACKEND,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def stop_server(server: subprocess.Popen) -> None:
    server.terminate()
    try:
        server.wait(timeout=10)
    except subprocess.TimeoutExpired:
        server.kill()


def poll(fn, predicate, seconds: int = 25):
    deadline = time.time() + seconds
    last = None
    while time.time() < deadline:
        last = fn()
        if predicate(last):
            return last
        time.sleep(0.5)
    return last


def main() -> None:  # noqa: C901 - a linear scripted flow is clearer than helpers
    TMP.mkdir(parents=True, exist_ok=True)
    if DB.exists():
        DB.unlink()

    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": f"sqlite:///{DB.as_posix()}",
            "DEBUG": "false",
            "APP_ENV": "development",
            "JWT_SECRET_KEY": "phase9-qa-secret-key-not-for-production",
            "SCHEDULER_ENABLED": "true",
            "SCHEDULER_POLL_SECONDS": "1",
            "AI_ENABLED": "false",
            "AI_PROVIDER": "gemini",
            "GEMINI_API_KEY": "",
        }
    )

    migrate = subprocess.run(
        [str(BACKEND / ".venv" / "Scripts" / "alembic.exe"), "upgrade", "head"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
    )
    check("migrate head", migrate.returncode == 0, migrate.stderr[-500:])

    server = start_server(PORT, env)
    fail_server = None
    try:
        wait_healthy(BASE)

        with httpx.Client(base_url=API, timeout=25) as http:
            health = http.get(f"{BASE}/health")
            check("health 200", health.status_code == 200, health.text)
            check("request id header", bool(health.headers.get("X-Request-ID")))
            ready = http.get(f"{BASE}/health/ready")
            check("readiness 200", ready.status_code == 200, ready.text)

            register = http.post(
                "/auth/register",
                json={
                    "name": "QA Owner",
                    "email": "qa-owner@example.com",
                    "password": "supersecret1",
                    "organization_name": "QA Academy",
                },
            )
            check("register 201", register.status_code == 201, register.text)
            session = register.json()
            org = session["user"]["organization"]
            headers = {"Authorization": f"Bearer {session['access_token']}"}

            duplicate = http.post(
                "/auth/register",
                json={
                    "name": "QA Owner",
                    "email": "qa-owner@example.com",
                    "password": "supersecret1",
                    "organization_name": "QA Academy",
                },
            )
            check("duplicate registration 409", duplicate.status_code == 409, duplicate.text)

            wrong_login = http.post(
                "/auth/login",
                json={"email": "qa-owner@example.com", "password": "wrong-password9"},
            )
            check(
                "wrong password 401 invalid_credentials",
                wrong_login.status_code == 401
                and wrong_login.json()["error"]["code"] == "invalid_credentials",
                wrong_login.text,
            )

            login = http.post(
                "/auth/login",
                json={"email": "qa-owner@example.com", "password": "supersecret1"},
            )
            check("login 200", login.status_code == 200, login.text)
            session = login.json()
            headers = {"Authorization": f"Bearer {session['access_token']}"}
            refresh_token = session["refresh_token"]

            me = http.get("/auth/me", headers=headers)
            check("me 200", me.status_code == 200 and me.json()["email"] == "qa-owner@example.com")
            owner_id = me.json()["id"]

            rotated = http.post("/auth/refresh", json={"refresh_token": refresh_token})
            check("refresh rotation 200", rotated.status_code == 200, rotated.text)
            pair = rotated.json()
            check("refresh returns new tokens", pair["refresh_token"] != refresh_token)
            headers = {"Authorization": f"Bearer {pair['access_token']}"}

            # A second login family, deliberately reused, must be detected without
            # invalidating the main session family.
            second = http.post(
                "/auth/login",
                json={"email": "qa-owner@example.com", "password": "supersecret1"},
            ).json()
            second_rotated = http.post(
                "/auth/refresh", json={"refresh_token": second["refresh_token"]}
            )
            check("second family rotates", second_rotated.status_code == 200, second_rotated.text)
            reused = http.post(
                "/auth/refresh", json={"refresh_token": second["refresh_token"]}
            )
            check(
                "old refresh token rejected as reuse",
                reused.status_code == 401 and reused.json()["error"]["code"] == "token_reused",
                reused.text,
            )

            created = http.post(
                "/leads",
                headers=headers,
                json={
                    "name": "Riya QA",
                    "email": "riya.qa@example.com",
                    "phone": "+919876501001",
                    "course_interest": "JEE",
                    "preferred_contact_method": "whatsapp",
                    "source": "referral",
                    "priority": "high",
                    "owner_id": owner_id,
                },
            )
            check("create lead 201", created.status_code == 201, created.text)
            lead = created.json()
            lead_id = lead["id"]
            check("lead owner resolved", lead["owner_name"] == "QA Owner", lead)

            duplicated_lead = http.post(
                "/leads",
                headers=headers,
                json={"name": "Riya QA again", "email": "riya.qa@example.com"},
            )
            check("duplicate lead 409", duplicated_lead.status_code == 409, duplicated_lead.text)

            listed = http.get(
                "/leads",
                headers=headers,
                params={"q": "Riya", "status": "new", "priority": "high", "sort": "created_at:desc"},
            )
            check(
                "search/filter/sort leads",
                listed.status_code == 200 and listed.json()["total"] == 1,
                listed.text,
            )

            detail = http.get(f"/leads/{lead_id}", headers=headers)
            check(
                "lead detail with counts",
                detail.status_code == 200
                and detail.json()["counts"]["notes"] == 0
                and detail.json()["counts"]["follow_ups_pending"] == 0,
                detail.text,
            )

            updated = http.patch(f"/leads/{lead_id}", headers=headers, json={"status": "contacted"})
            check(
                "lead status transition",
                updated.status_code == 200 and updated.json()["status"] == "contacted",
                updated.text,
            )
            illegal = http.patch(f"/leads/{lead_id}", headers=headers, json={"status": "new"})
            check(
                "illegal status transition 409",
                illegal.status_code == 409
                and illegal.json()["error"]["code"] == "invalid_transition",
                illegal.text,
            )

            note = http.post(
                f"/leads/{lead_id}/notes",
                headers=headers,
                json={"body": "Called about the weekend batch."},
            )
            check("create note 201", note.status_code == 201, note.text)
            note_id = note.json()["id"]
            notes = http.get(f"/leads/{lead_id}/notes", headers=headers, params={"page_size": 100})
            check("list notes", notes.status_code == 200 and len(notes.json()["items"]) == 1, notes.text)
            patched = http.patch(
                f"/notes/{note_id}", headers=headers, json={"body": "Called; fee details sent."}
            )
            check(
                "update note",
                patched.status_code == 200 and patched.json()["body"] == "Called; fee details sent.",
                patched.text,
            )
            aliased_patch = http.patch(
                f"/leads/{lead_id}/notes/{note_id}",
                headers=headers,
                json={"body": "Alias route works."},
            )
            check("alias note update", aliased_patch.status_code == 200, aliased_patch.text)

            activity = http.get(f"/leads/{lead_id}/activity", headers=headers)
            check(
                "activity includes transitions and notes",
                activity.status_code == 200
                and {item["type"] for item in activity.json()["items"]}
                >= {"lead_created", "status_changed", "note_added", "note_updated"},
                activity.text,
            )

            due = (datetime.now(UTC) + timedelta(days=1)).isoformat()
            follow_up = http.post(
                "/follow-ups",
                headers=headers,
                json={"lead_id": lead_id, "due_at": due, "notes": "Confirm demo class."},
            )
            check("create follow-up 201", follow_up.status_code == 201, follow_up.text)
            follow_up_id = follow_up.json()["id"]
            duplicate_follow_up = http.post(
                "/follow-ups",
                headers=headers,
                json={"lead_id": lead_id, "due_at": due},
            )
            check(
                "duplicate pending follow-up 409",
                duplicate_follow_up.status_code == 409
                and duplicate_follow_up.json()["error"]["code"] == "duplicate_pending_follow_up",
                duplicate_follow_up.text,
            )
            bucket = http.get("/follow-ups", headers=headers, params={"scope": "upcoming"})
            check(
                "follow-up bucket count",
                bucket.status_code == 200 and bucket.json()["counts"]["upcoming"] == 1,
                bucket.text,
            )
            one_follow_up = http.get(f"/follow-ups/{follow_up_id}", headers=headers)
            check("read one follow-up", one_follow_up.status_code == 200, one_follow_up.text)
            completed = http.post(f"/follow-ups/{follow_up_id}/complete", headers=headers)
            check("complete follow-up 204", completed.status_code == 204, completed.text)
            twice = http.post(f"/follow-ups/{follow_up_id}/complete", headers=headers)
            check(
                "complete twice 409",
                twice.status_code == 409 and twice.json()["error"]["code"] == "invalid_transition",
                twice.text,
            )

            automations = http.get("/automations", headers=headers)
            check(
                "five automations provisioned",
                automations.status_code == 200 and len(automations.json()) == 5,
                automations.text,
            )
            inactive = next(
                item for item in automations.json() if item["key"] == "inactive_lead_detection"
            )
            toggled = http.patch(
                f"/automations/{inactive['id']}",
                headers=headers,
                json={"is_enabled": True},
            )
            check(
                "automation toggle",
                toggled.status_code == 200 and toggled.json()["is_enabled"] is True,
                toggled.text,
            )
            one_automation = http.get(f"/automations/{inactive['id']}", headers=headers)
            check("read one automation", one_automation.status_code == 200, one_automation.text)

            runs = poll(
                lambda: http.get(
                    "/automation-runs", headers=headers, params={"lead_id": lead_id, "page_size": 100}
                ).json(),
                lambda body: body["total"] >= 2
                and all(item["status"] in {"succeeded", "skipped", "failed"} for item in body["items"]),
            )
            check(
                "lead-created runs execute",
                runs["total"] >= 2 and all(item["status"] == "succeeded" for item in runs["items"]),
                runs,
            )

            notifications = poll(
                lambda: http.get("/notifications", headers=headers, params={"page_size": 100}).json(),
                lambda body: body["total"] >= 2,
            )
            check(
                "notification records written",
                notifications["total"] >= 2,
                notifications,
            )
            check(
                "delivery stays log-only",
                all(
                    item["status"] == "logged"
                    and item["provider"] == "recorded_only"
                    and item["sent_at"] is None
                    for item in notifications["items"]
                ),
                notifications["items"],
            )

            summary = http.get("/dashboard/summary", headers=headers, params={"days": 7})
            check(
                "dashboard summary",
                summary.status_code == 200 and summary.json()["total_leads"] == 1,
                summary.text,
            )
            trends = http.get("/dashboard/trends", headers=headers, params={"days": 7})
            check(
                "dashboard trends",
                trends.status_code == 200 and len(trends.json()["points"]) == 7,
                trends.text,
            )
            sources = http.get("/dashboard/sources", headers=headers, params={"days": 7})
            check("dashboard sources", sources.status_code == 200, sources.text)
            upcoming = http.get("/dashboard/upcoming-follow-ups", headers=headers)
            check("dashboard upcoming", upcoming.status_code == 200, upcoming.text)
            recent = http.get("/dashboard/recent-activity", headers=headers)
            check(
                "dashboard recent activity",
                recent.status_code == 200 and len(recent.json()) >= 1,
                recent.text,
            )

            today = datetime.now(UTC).date().isoformat()
            overview = http.get(
                "/analytics/overview", headers=headers, params={"from": today, "to": today}
            )
            check(
                "analytics overview derived numbers",
                overview.status_code == 200
                and overview.json()["total_leads"] == 1
                and overview.json()["enquiries_in_period"] == 1,
                overview.text,
            )
            timeseries = http.get(
                "/analytics/timeseries",
                headers=headers,
                params={"from": today, "to": today, "interval": "day"},
            )
            check(
                "analytics timeseries",
                timeseries.status_code == 200 and len(timeseries.json()["points"]) == 1,
                timeseries.text,
            )
            breakdown = http.get(
                "/analytics/breakdown",
                headers=headers,
                params={"from": today, "to": today, "dimension": "source"},
            )
            check(
                "analytics breakdown",
                breakdown.status_code == 200 and breakdown.json()["items"],
                breakdown.text,
            )
            follow_stats = http.get(
                "/analytics/follow-ups", headers=headers, params={"from": today, "to": today}
            )
            check("analytics follow-ups", follow_stats.status_code == 200, follow_stats.text)

            form = http.get(f"/public/forms/{org['public_form_key']}")
            check(
                "public form lookup",
                form.status_code == 200 and form.json()["organization"]["display_name"],
                form.text,
            )
            enquiry = {
                "name": "Public Enquiry",
                "email": "public.qa@example.com",
                "phone": "+919876501002",
                "course_interest": "NEET",
                "preferred_contact_method": "phone",
                "message": "Please call after 5pm.",
                "honeypot": "",
            }
            submitted = http.post(f"/public/forms/{org['public_form_key']}/enquiries", json=enquiry)
            check(
                "public enquiry saved",
                submitted.status_code == 201 and submitted.json()["duplicate"] is False,
                submitted.text,
            )
            merged = http.post(
                f"/public/forms/{org['public_form_key']}/enquiries",
                json={**enquiry, "message": "Second question."},
            )
            check(
                "public enquiry duplicate merge",
                merged.status_code == 201 and merged.json()["duplicate"] is True,
                merged.text,
            )
            public_leads = http.get("/leads", headers=headers, params={"page_size": 100})
            check(
                "public enquiry visible in workspace",
                public_leads.status_code == 200 and public_leads.json()["total"] == 2,
                public_leads.text,
            )

            status = http.get("/ai/status", headers=headers)
            body = status.json()
            check(
                "ai status honest",
                status.status_code == 200
                and body["enabled"] is False
                and body["provider"] is None
                and body["model"] is None
                and set(body["features"])
                == {"summary", "insights", "reply_draft", "next_step"},
                body,
            )
            for suffix, payload in (
                ("summary", None),
                ("insights", None),
                ("reply-draft", {"tone": "friendly"}),
                ("next-step", None),
            ):
                generated = http.post(f"/ai/leads/{lead_id}/{suffix}", headers=headers, json=payload)
                check(
                    f"ai {suffix} unavailable",
                    generated.status_code == 503
                    and generated.json()["error"]["code"] == "ai_unavailable",
                    generated.text,
                )
            suggestions = http.get("/ai/suggestions", headers=headers, params={"lead_id": lead_id})
            check(
                "ai writes nothing when disabled",
                suggestions.status_code == 200 and suggestions.json()["total"] == 0,
                suggestions.text,
            )

            missing = http.get(f"/leads/{uuid.uuid4()}", headers=headers)
            check(
                "unknown lead 404",
                missing.status_code == 404 and missing.json()["error"]["code"] == "not_found",
                missing.text,
            )
            malformed = http.get("/leads/not-a-uuid", headers=headers)
            check("malformed id 422", malformed.status_code == 422, malformed.text)
            anonymous = http.get("/leads")
            check(
                "unauthenticated 401",
                anonymous.status_code == 401
                and anonymous.json()["error"]["code"] == "unauthorized",
                anonymous.text,
            )
            garbage = http.get("/leads", headers={"Authorization": "Bearer not-a-real-token"})
            check("garbage token 401", garbage.status_code == 401, garbage.text)

            other = http.post(
                "/auth/register",
                json={
                    "name": "QA Other",
                    "email": "qa-other@example.com",
                    "password": "supersecret1",
                    "organization_name": "QA Other Academy",
                },
            )
            check("second workspace 201", other.status_code == 201, other.text)
            other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}

            for method, path, kwargs in (
                ("get", f"/leads/{lead_id}", {}),
                ("patch", f"/leads/{lead_id}", {"json": {"status": "lost"}}),
                ("get", f"/leads/{lead_id}/notes", {}),
                ("get", f"/follow-ups/{follow_up_id}", {}),
                ("post", f"/ai/leads/{lead_id}/summary", {}),
            ):
                response = getattr(http, method)(path, headers=other_headers, **kwargs)
                check(
                    f"cross-workspace {method} {path} is 404",
                    response.status_code == 404,
                    response.text,
                )

            denied_reset = http.post("/demo/reset", headers=headers)
            check("demo reset scoped to demo org", denied_reset.status_code == 403, denied_reset.text)

            with sqlite3.connect(DB) as db:
                db.execute(
                    "UPDATE organizations SET is_demo = 1 WHERE id = ?",
                    (org["id"].replace("-", ""),),
                )
                db.commit()
            reset = http.post("/demo/reset", headers=headers)
            check(
                "demo reset clears workspace",
                reset.status_code == 200 and reset.json()["leads"] == 2,
                reset.text,
            )
            emptied = http.get("/leads", headers=headers)
            check("workspace empty after reset", emptied.json()["total"] == 0, emptied.text)

            logout = http.post(
                "/auth/logout", headers=headers, json={"refresh_token": pair["refresh_token"]}
            )
            check("logout 204", logout.status_code == 204, logout.text)
            revoked = http.get("/auth/me", headers=headers)
            check(
                "access token revoked",
                revoked.status_code == 401
                and revoked.json()["error"]["code"] == "unauthorized",
                revoked.text,
            )

        # Failure injection: a database that cannot be opened. Startup validates
        # the connection, so the process fails fast instead of serving a
        # half-broken app. Runtime readiness 503 is covered by unit tests.
        blocker = TMP / "db-down"
        blocker.mkdir(parents=True, exist_ok=True)
        database_path = blocker / "leadflow.db"
        database_path.mkdir(exist_ok=True)  # a directory cannot be opened as a database
        broken_env = env.copy()
        broken_env.update(
            {
                "DATABASE_URL": f"sqlite:///{database_path.as_posix()}",
                "SCHEDULER_ENABLED": "false",
            }
        )
        broken_log = TMP / "broken-startup.log"
        with broken_log.open("w", encoding="utf-8") as handle:
            fail_server = subprocess.Popen(
                [
                    str(BACKEND / ".venv" / "Scripts" / "python.exe"),
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(FAIL_PORT),
                    "--log-level",
                    "info",
                ],
                cwd=BACKEND,
                env=broken_env,
                stdout=handle,
                stderr=subprocess.STDOUT,
            )
            try:
                exit_code = fail_server.wait(timeout=25)
            except subprocess.TimeoutExpired:
                fail_server.kill()
                fail_server.wait(timeout=10)
                check("db-down server fails fast", False, "server kept running")
            else:
                check("db-down server fails fast", exit_code != 0, exit_code)
        log_text = broken_log.read_text(encoding="utf-8", errors="replace")
        check(
            "db-down failure is logged honestly",
            "Database readiness check failed" in log_text
            or "Application startup failed" in log_text,
            log_text[-800:],
        )
        fail_server = None
    finally:
        if fail_server is not None:
            stop_server(fail_server)
        stop_server(server)

    with sqlite3.connect(DB) as db:
        rows = db.execute("SELECT COUNT(*) FROM ai_suggestions").fetchone()[0]
    check("ai_suggestions empty after QA", rows == 0, rows)

    elapsed = time.time() - started
    print(json_dumps({"passed": len(checks), "seconds": round(elapsed, 1), "checks": checks}))


def json_dumps(payload: object) -> str:
    import json

    return json.dumps(payload, indent=2)


if __name__ == "__main__":
    main()
