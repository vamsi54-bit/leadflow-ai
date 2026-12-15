"""In-process scheduler: lifecycle, tick execution, isolation and recovery."""

from __future__ import annotations

import asyncio
import shutil
from datetime import timedelta
from pathlib import Path
from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.automation.engine import TickResult, process_tick, recover_stale_runs
from app.automation.scheduler import AutomationScheduler
from app.database.types import utcnow
from app.main import create_app
from app.models.automation import AutomationRun
from tests.conftest import DatabaseHarness, make_settings


def _create_lead(client: TestClient, headers: dict[str, str]) -> dict[str, object]:
    response = client.post(
        "/api/v1/leads",
        headers=headers,
        json={
            "name": "Scheduler Lead",
            "email": "scheduler@example.com",
            "course_interest": "JEE",
            "source": "referral",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _run_ids(app: FastAPI) -> list[UUID]:
    with app.state.session_factory() as db:
        return list(
            db.scalars(
                select(AutomationRun.id)
                .where(AutomationRun.status == "queued")
                .order_by(AutomationRun.created_at)
            ).all()
        )


def test_disabled_scheduler_never_starts(db: DatabaseHarness) -> None:
    scheduler = AutomationScheduler(db.session_factory, db.settings)

    async def scenario() -> None:
        await scheduler.start()
        assert scheduler.running is False
        await scheduler.stop()

    asyncio.run(scenario())


def test_scheduler_start_and_stop_are_idempotent(db: DatabaseHarness) -> None:
    settings = make_settings(
        database_url=db.settings.database_url,
        scheduler_enabled=True,
        scheduler_poll_seconds=3600,
    )
    scheduler = AutomationScheduler(db.session_factory, settings)

    async def scenario() -> None:
        await scheduler.start()
        task = scheduler._task
        assert scheduler.running is True
        await scheduler.start()
        assert scheduler._task is task
        assert scheduler.running is True
        await scheduler.stop()
        assert scheduler.running is False
        await scheduler.stop()
        assert scheduler.running is False

    asyncio.run(scenario())


def test_test_app_lifespan_does_not_start_background_ticks(
    client: TestClient,
) -> None:
    assert client.app.state.scheduler.running is False


def test_lifespan_starts_and_stops_the_scheduler(
    tmp_path: Path, migrated_template: Path
) -> None:
    database_path = tmp_path / "lifecycle.db"
    shutil.copyfile(migrated_template, database_path)
    app = create_app(
        make_settings(
            database_url=f"sqlite:///{database_path.as_posix()}",
            scheduler_enabled=True,
            scheduler_poll_seconds=3600,
        )
    )
    try:
        with TestClient(app) as test_client:
            assert test_client.app.state.scheduler.running is True
        assert app.state.scheduler.running is False
    finally:
        app.state.engine.dispose()


def test_tick_once_executes_queued_runs(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    _create_lead(client, user.headers)
    scheduler = AutomationScheduler(app.state.session_factory, app.state.settings)

    result = scheduler.tick_once()

    assert isinstance(result, TickResult)
    assert result.execution.selected == 2
    assert result.execution.succeeded == 2
    with app.state.session_factory() as db:
        runs = db.scalars(select(AutomationRun)).all()
        assert all(run.status == "succeeded" for run in runs)


def test_tick_isolates_failing_jobs(
    client: TestClient, register_user, app: FastAPI, monkeypatch
) -> None:
    user = register_user()
    _create_lead(client, user.headers)

    def boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("job exploded")

    monkeypatch.setattr("app.automation.engine.recover_stale_runs", boom)
    monkeypatch.setattr(
        "app.services.automations.enqueue_follow_up_due_runs", boom
    )
    monkeypatch.setattr(
        "app.services.automations.enqueue_inactive_lead_runs", boom
    )
    monkeypatch.setattr("app.automation.engine._prune_rate_limits", boom)

    result = process_tick(app.state.session_factory, app.state.settings)

    assert result.recovered == 0
    assert result.enqueued_follow_ups == 0
    assert result.enqueued_inactive_leads == 0
    assert result.pruned_rate_limit_events == 0
    assert result.execution.succeeded == 2


def test_scheduler_tick_failure_is_swallowed(db: DatabaseHarness, monkeypatch) -> None:
    settings = make_settings(
        database_url=db.settings.database_url,
        scheduler_enabled=True,
        scheduler_poll_seconds=3600,
    )
    scheduler = AutomationScheduler(db.session_factory, settings)

    def boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("tick exploded")

    monkeypatch.setattr("app.automation.scheduler.process_tick", boom)

    # A crashing tick must not escape the loop and kill the scheduler.
    asyncio.run(scheduler._run_once())


def test_recover_stale_runs_requeues_or_fails(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    _create_lead(client, user.headers)
    run_ids = _run_ids(app)
    assert len(run_ids) == 2
    now = utcnow()
    stale_start = now - timedelta(minutes=30)

    with app.state.session_factory() as db:
        retryable = db.get(AutomationRun, run_ids[0])
        retryable.status = "running"
        retryable.started_at = stale_start
        retryable.attempt_count = 1
        exhausted = db.get(AutomationRun, run_ids[1])
        exhausted.status = "running"
        exhausted.started_at = stale_start
        exhausted.attempt_count = 3
        db.commit()

    recovered = recover_stale_runs(
        app.state.session_factory, app.state.settings, now=now
    )

    assert recovered == 2
    with app.state.session_factory() as db:
        retryable = db.get(AutomationRun, run_ids[0])
        exhausted = db.get(AutomationRun, run_ids[1])
        assert retryable.status == "queued"
        assert retryable.error_code == "worker_lost"
        assert retryable.scheduled_for is not None
        assert exhausted.status == "failed"
        assert exhausted.finished_at is not None
        assert exhausted.error_code == "worker_lost"


def test_external_scheduler_trigger_is_hidden_when_not_configured(
    client: TestClient,
) -> None:
    response = client.post("/api/v1/internal/scheduler/tick")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_external_scheduler_trigger_requires_the_configured_token(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    _create_lead(client, user.headers)
    token = "phase10-scheduler-trigger-token-with-enough-length"
    app.state.settings = make_settings(
        database_url=app.state.settings.database_url,
        scheduler_trigger_token=token,
    )

    missing = client.post("/api/v1/internal/scheduler/tick")
    wrong = client.post(
        "/api/v1/internal/scheduler/tick",
        headers={"X-Scheduler-Token": "not-the-token"},
    )

    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "unauthorized"
    assert missing.headers["www-authenticate"] == "Scheduler"
    assert wrong.status_code == 401
    with app.state.session_factory() as db:
        assert {run.status for run in db.scalars(select(AutomationRun)).all()} == {"queued"}

    first = client.post(
        "/api/v1/internal/scheduler/tick",
        headers={"X-Scheduler-Token": token},
    )
    second = client.post(
        "/api/v1/internal/scheduler/tick",
        headers={"X-Scheduler-Token": token},
    )

    assert first.status_code == 200, first.text
    assert first.json()["execution"]["selected"] == 2
    assert first.json()["execution"]["succeeded"] == 2
    assert second.status_code == 200
    assert second.json()["execution"]["selected"] == 0
    with app.state.session_factory() as db:
        assert {run.status for run in db.scalars(select(AutomationRun)).all()} == {"succeeded"}


def test_recover_stale_runs_ignores_recent_workers(
    client: TestClient, register_user, app: FastAPI
) -> None:
    user = register_user()
    _create_lead(client, user.headers)
    run_ids = _run_ids(app)
    now = utcnow()

    with app.state.session_factory() as db:
        run = db.get(AutomationRun, run_ids[0])
        run.status = "running"
        run.started_at = now - timedelta(minutes=1)
        run.attempt_count = 1
        db.commit()

    assert (
        recover_stale_runs(app.state.session_factory, app.state.settings, now=now)
        == 0
    )
    with app.state.session_factory() as db:
        run = db.get(AutomationRun, run_ids[0])
        assert run.status == "running"
