# Backend Guide — LeadFlow AI

Phase 8 adds a provider-agnostic AI layer with Gemini behind an environment switch. The
follow-up/automation engine, auth and lead foundation from Phases 5–7 are unchanged. With no
credentials the API still reports an honest unavailable state and generation returns
`503 ai_unavailable`; with credentials it returns validated, reviewable suggestions and never
mutates a lead or sends a message.

Last verified: 2026-12-14 on Windows 11, Python 3.12.10, SQLite 3.49.1.

---

## 1. Stack and pins

| Package | Version | Purpose |
|---|---|---|
| fastapi | 0.166.0 | ASGI framework, OpenAPI generation |
| uvicorn | 0.56.0 | ASGI server |
| pydantic | 2.14.4 | Request/response validation |
| pydantic-settings | 2.16.4 | Typed environment configuration |
| email-validator | 2.4.0 | `EmailStr` support |
| SQLAlchemy | 2.0.59 | ORM and connection pooling |
| alembic | 1.20.1 | Schema migrations (source of truth) |
| argon2-cffi | 25.1.0 | Argon2id password hashing |
| PyJWT | 2.15.1 | HS256 access tokens |
| tzdata | 2026.6 | IANA timezone data on Windows |
| pytest | 9.2.0 | Test runner |
| httpx | 0.29.0 | Test client transport |
| ruff | 0.17.6 | Linting |

Runtime pins live in `backend/requirements.txt`; test and lint pins in
`backend/requirements-dev.txt`, which includes the runtime file.

---

## 2. First-time setup

Run from `D:\LeadFlow-AI`:

```powershell
Copy-Item .env.example .env
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
```

Run from `D:\LeadFlow-AI\backend`:

```powershell
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Then open:

| URL | Purpose |
|---|---|
| <http://localhost:8000/health> | Liveness (no database access) |
| <http://localhost:8000/health/ready> | Readiness (`SELECT 1`) |
| <http://localhost:8000/api/docs> | Swagger UI |
| <http://localhost:8000/api/redoc> | ReDoc |
| <http://localhost:8000/api/openapi.json> | OpenAPI document |

Stop the server with `Ctrl+C`.

### Why `cd backend`?

`alembic.ini`, `alembic/` and the `app` package are relative to `backend/`. The interpreter path
`.\.venv\Scripts\python.exe` is also simplest from there. Backend commands can be run from the
repository root with explicit paths, but do not mix the two working directories in one command.

---

## 3. Everyday commands

| Task | Command (from `backend\`) |
|---|---|
| Start API with reload | `.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000` |
| Start API without reload | `.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000` |
| Apply migrations | `.\.venv\Scripts\alembic.exe upgrade head` |
| Roll back everything | `.\.venv\Scripts\alembic.exe downgrade base` |
| Create a new migration | `.\.venv\Scripts\alembic.exe revision --autogenerate -m "describe change"` |
| Show current revision | `.\.venv\Scripts\alembic.exe current` |
| Run the test suite | `.\.venv\Scripts\python.exe -m pytest` |
| Lint | `.\.venv\Scripts\ruff.exe check .` |

`pytest` configuration and ruff rules live in `backend/pyproject.toml`. Tests use
`pythonpath = ["."]`, so they import `app` correctly from `backend/`.

---

## 4. Configuration

Settings are read once by `app/core/config.py` (`get_settings()` is cached). From highest to
lowest precedence: explicit constructor arguments, process environment, `backend/.env`, then the
repository-root `.env`. `.env.example` at the repository root is the single documented template;
do not create a second one under `backend/`.

| Key | Default | Notes |
|---|---|---|
| `APP_ENV` | `development` | `development`, `test` or `production` |
| `DEBUG` | `true` | Must be `false` in production |
| `LOG_LEVEL` | `INFO` | Case-insensitive; validated |
| `DATABASE_URL` | `sqlite:///./data/leadflow.db` | SQLite (dev/test) or PostgreSQL URL. `postgresql://` is normalised to `postgresql+psycopg://`; production rejects SQLite. Logs show a redacted URL (password and query hidden) |
| `JWT_SECRET_KEY` | development placeholder | Production requires ≥32 characters and no placeholder value |
| `JWT_ALGORITHM` | `HS256` | Only HS256 is accepted |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | 5–1440 |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | 1–30 |
| `PASSWORD_RESET_EXPIRE_MINUTES` | `30` | 5–120 |
| `LOGIN_RATE_LIMIT_ATTEMPTS` | `10` | Per IP + email per 15 minutes |
| `REGISTER_RATE_LIMIT_PER_HOUR` | `5` | Per IP |
| `PASSWORD_RESET_RATE_LIMIT_PER_HOUR` | `3` | Per email |
| `AUTHENTICATED_RATE_LIMIT_PER_HOUR` | `600` | Per authenticated user |
| `FRONTEND_ORIGIN` | `http://localhost:5173` | Exact origin or comma-separated list of exact origins; no wildcard, credentials, path, query or trailing slash. Production requires `https://` for every entry |
| `FOLLOW_UP_MIN_LEAD_MINUTES` | `5` | Minimum future offset for a new/rescheduled follow-up due date |
| `AUTOMATION_MAX_ATTEMPTS` | `3` | Transient delivery retries per run (1–3) |
| `SCHEDULER_ENABLED` | `true` | In-process scheduler; tests set `false` and drive ticks explicitly |
| `SCHEDULER_POLL_SECONDS` | `60` | Seconds between ticks (1–3600) |
| `SCHEDULER_BATCH_SIZE` | `25` | Runs claimed per execution pass (1–500) |
| `SCHEDULER_STALE_AFTER_MINUTES` | `10` | A `running` run older than this is recovered as abandoned |
| `SCHEDULER_TRIGGER_TOKEN` | blank | Shared secret for `POST /api/v1/internal/scheduler/tick` (`X-Scheduler-Token`). Blank hides the route (404) outside production; production requires a random value ≥32 chars. Compared in constant time |
| `EXPOSE_API_DOCS` | unset | `/api/docs`, `/api/redoc`, `/api/openapi.json`. Defaults on outside production and off in production unless explicitly `true` |
| `ENQUIRY_RATE_LIMIT_PER_HOUR` | `5` | Per-IP public enquiry window (1–100) |
| `ENQUIRY_IDENTIFIER_RATE_LIMIT_PER_HOUR` | `3` | Per normalised email+phone window; consumed atomically with the IP bucket (1–100) |
| `PUBLIC_FORM_RATE_LIMIT_PER_HOUR` | `120` | Per-IP reads of a public form key (1–10,000) |
| `TRUSTED_PROXY_HOPS` | `0` | Number of trusted reverse-proxy hops at the right of `X-Forwarded-For`. Use `1` on Render; `0` ignores the header entirely |
| `MAX_REQUEST_BODY_BYTES` | `65536` | JSON body ceiling outside the public form |
| `PUBLIC_MAX_REQUEST_BODY_BYTES` | `16384` | JSON body ceiling for `/api/v1/public/*`; may not exceed the general ceiling |
| `EMAIL_PROVIDER` | blank | Blank records intent only (`recorded_only`). `brevo` transmits through Brevo and requires `BREVO_API_KEY` and `EMAIL_FROM` in production |
| `BREVO_API_KEY` | blank | Backend-only Brevo API key; never logged |
| `BREVO_TIMEOUT_SECONDS` | `10` | Provider request timeout (1–60) |
| `EMAIL_FROM` | blank | Verified Brevo sender address used as `sender.email` |
| `EMAIL_RATE_LIMIT_PER_RECIPIENT_PER_DAY` | `5` | Additive daily cap per normalised recipient |
| `EMAIL_RATE_LIMIT_PER_WORKSPACE_PER_DAY` | `200` | Additive daily cap per workspace |
| `EMAIL_RATE_LIMIT_GLOBAL_PER_DAY` | `300` | Additive daily cap across the deployment |
| `DATA_RETENTION_ENABLED` | `true` | Scheduler runs the purge job each tick; `false` is a deliberate forensic hold |
| `LEAD_SOFT_DELETE_RETENTION_DAYS` | `30` | Soft-deleted leads are permanently removed after this window |
| `SESSION_RETENTION_DAYS` | `30` | Expired/revoked sessions are removed after this window |
| `ACTIVITY_RETENTION_DAYS` | `730` | Activity history window |
| `NOTIFICATION_RETENTION_DAYS` | `365` | Delivery-log window |
| `AUTOMATION_RUN_RETENTION_DAYS` | `365` | Completed run window |
| `AI_SUGGESTION_RETENTION_DAYS` | `365` | Stored suggestion window |
| `PASSWORD_RESET_TOKEN_RETENTION_DAYS` | `7` | Expired/used reset tokens are kept this long for audit before purging |
| `IDEMPOTENCY_TTL_HOURS` | `24` | Client `Idempotency-Key` replay window (1–168) |
| `DB_DISABLE_PREPARED_STATEMENTS` | `false` | Disable psycopg prepared statements; auto-enabled for Neon `-pooler` hosts |
| `AI_ENABLED` | `false` | Master switch. Generation is unavailable unless this is `true` **and** a supported provider and key are configured. |
| `AI_PROVIDER` | `gemini` | Only `gemini` is implemented; any other value reports `enabled=false` with a clear reason. |
| `GEMINI_API_KEY` | blank | Backend-only secret. Blank means `enabled=false`; it is never logged or sent to the browser. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Plain model id (≤80 chars, no spaces or slashes). |
| `AI_REQUEST_TIMEOUT_SECONDS` | `10` | 1–60; bounds each provider call. |
| `AI_MAX_OUTPUT_TOKENS` | `1024` | 64–8192; request-level output ceiling. |
| `AI_RATE_LIMIT_PER_USER_PER_HOUR` | `10` | Rolling-hour generation limit per user (1–1000). |
| `AI_RATE_LIMIT_PER_WORKSPACE_PER_DAY` | `30` | Rolling-24-hour generation limit per workspace (1–10,000). |
| `AI_RATE_LIMIT_GLOBAL_PER_DAY` | `100` | Rolling-24-hour generation limit across all workspaces (1–100,000). |

Relative SQLite paths resolve against `backend/`, so `sqlite:///./data/leadflow.db` means the
same file whether Uvicorn starts from the repository root or from `backend/`. The parent
directory is created automatically.

Production startup fails fast when `DEBUG=true`, the JWT secret or `SCHEDULER_TRIGGER_TOKEN` is
missing/short/placeholder, `DATABASE_URL` is SQLite, malformed PostgreSQL (missing host/database),
or any `FRONTEND_ORIGIN` is not HTTPS. Development tolerates these so the project runs out of the
box; PostgreSQL URLs using `postgresql+psycopg2://` are rejected (the app pins psycopg 3).

---

## 5. Application structure

```
backend/
  app/
    main.py                 Application factory, lifespan, CORS, middleware, routers
    api/
      deps.py              Principal, bearer auth, session checks, rate-limit helper
      query.py             CSV enum filter parsing
      router.py            /api/v1 router
      routes/              auth, organizations, leads, notes, activity, meta, health,
                           follow_ups, automations, dashboard, analytics, public, demo, ai
    core/
      config.py             Typed Settings and path resolution
      security.py           Argon2id, opaque tokens, SHA-256, HMAC, JWT
      logging.py            UTC structured logging + request-id context
      middleware.py         X-Request-ID on every response
      errors.py             Domain errors + one error envelope + handlers
      rate_limit.py         Database-backed sliding-window limiter
    database/
      base.py               Declarative Base with a naming convention
      types.py              UTCDateTime, enum check helper, UTC helpers
      session.py            Engine/session factory, get_db, session_scope
      initialization.py     Connection check, missing-table check, dev schema helpers
    models/                 13 SQLAlchemy models + enums + mixins
    schemas/                Pydantic request/response contracts
    automation/             engine.py (executor), scheduler.py, providers.py, templates.py
    ai/                     provider.py, gemini.py, prompts.py, validation.py
    services/               auth, leads/notes/activity, organizations, automations, follow_ups,
                           dashboard, analytics, enquiries, demo, ai
  alembic/
    env.py                  Imports every model; URL from Settings; SQLite batch mode
    versions/0001_initial_schema.py, 0002_phase6_pending_follow_up_unique.py,
             0003_phase8_ai_kinds.py
  tests/                    pytest suite
  alembic.ini
  pyproject.toml
  requirements.txt
  requirements-dev.txt
```

The factory is `create_app(settings)`. It stores the engine and session factory on `app.state`,
which keeps tests hermetic: no test ever opens the development database.

```python
from app.main import create_app
from app.core.config import Settings

app = create_app(Settings(database_url="sqlite:///:memory:", app_env="test"))
```

### Lifespan

Startup logs the environment and database target, executes `SELECT 1`, and warns (does not crash)
when tables are missing. When `SCHEDULER_ENABLED=true` it also starts one asyncio scheduler task and
publishes it as `app.state.scheduler`; shutdown stops the task, then disposes the engine. The
application never creates tables implicitly — `alembic upgrade head` is the only supported way to
build a schema.

---

## 6. Database

### Tables (13)

| Table | Purpose |
|---|---|
| `organizations` | Workspace boundary; every tenant row carries `organization_id` |
| `users` | Owner identity; unique email, password hash, active flag |
| `sessions` | Refresh-token families, rotation and revocation |
| `password_reset_tokens` | Single-use, hashed reset tokens |
| `leads` | Pipeline entity, soft delete via `deleted_at` |
| `lead_notes` | Notes with optional author |
| `follow_ups` | Commitments with due time and lifecycle status |
| `activities` | Append-only audit trail with JSON `metadata` |
| `automations` | Five seeded workflow definitions |
| `automation_runs` | Execution ledger with a unique idempotency key |
| `notifications` | Email delivery attempts and honest delivery state |
| `ai_suggestions` | Stored, review-first AI output |
| `rate_limit_events` | Sliding-window request events |

### Conventions

- UUIDv4 primary keys (`sqlalchemy.Uuid`) for business tables; `rate_limit_events` uses an
  autoincrementing integer.
- All timestamps are timezone-aware UTC in Python. `UTCDateTime` normalises writes to UTC and
  reattaches UTC on read, including on SQLite, which stores naive strings.
- snake_case table and column names; snake_case JSON.
- Deterministic constraint names through a `MetaData` naming convention, so Alembic can alter
  and drop constraints later.
- Enum-like columns are strings with `CHECK (column IN (...))`, not database `ENUM` types. This
  is identical on SQLite and PostgreSQL.
- Foreign keys use explicit `ondelete` behaviour: `CASCADE` for tenant-owned rows, `SET NULL` for
  optional authorship and actor links.
- SQLite foreign-key enforcement is enabled with `PRAGMA foreign_keys=ON` on every connection.
- No PostgreSQL-only types, functions or syntax. JSON is stored with SQLAlchemy `JSON`, which maps
  to `JSONB`-compatible `JSON` on PostgreSQL and text on SQLite.
- `Activity.metadata` is exposed in Python as `metadata_` because SQLAlchemy reserves `metadata`
  on declarative classes; the database column keeps the documented name.

### Migrations

The initial revision is `0001_initial_schema`, followed by
`0002_phase6_pending_follow_up_unique`. Migration `0002` adds the partial unique index
`uq_follow_ups_pending_lead` on `follow_ups(lead_id) WHERE status = 'pending'` (via
`op.create_index(..., sqlite_where=..., postgresql_where=...)`), so two concurrent requests cannot
both create a pending follow-up for one lead. Both migrations are portable between SQLite and
PostgreSQL. The test suite builds its database by running every migration, so models and migrations
cannot drift without failing the parity test.

Verified locally:

```
alembic upgrade head      -> 13 business tables + alembic_version
alembic downgrade base    -> all tables dropped
alembic upgrade head      -> 13 business tables restored
alembic check             -> No new upgrade operations detected
```

---

## 7. API surface (Phases 4–6)

### `GET /health`

Liveness only. Does not touch the database.

```json
{"status": "ok", "version": "0.1.0", "time": "2026-12-10T11:59:22.381449Z"}
```

### `GET /health/ready`

Executes `SELECT 1`. Returns `200` when the database answers and the standard `503` envelope when
it does not.

```json
{"status": "ok", "database": "ok"}
```

### Error envelope

Every error — validation, domain, HTTP, rate limit and unhandled — uses one shape:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request body is invalid.",
    "details": [
      {"field": "quantity", "issue": "Input should be a valid integer.", "type": "int_parsing"}
    ],
    "request_id": "c2eaa561-c091-48fd-bf44-93755e059327"
  }
}
```

| Status | Code |
|---|---|
| 400 | `bad_request` |
| 401 | `unauthorized` |
| 403 | `forbidden` |
| 404 | `not_found` |
| 405 | `method_not_allowed` |
| 409 | `conflict` / `invalid_transition` |
| 413 | `payload_too_large` |
| 415 | `unsupported_media_type` |
| 422 | `validation_error` / `unsupported_filter` |
| 429 | `rate_limited` / `ai_quota_exceeded` |
| 500 | `internal_error` |
| 502 | `ai_invalid_response` |
| 503 | `service_unavailable` / `ai_unavailable` / `ai_provider_error` |
| 504 | `ai_timeout` |

Authentication-specific codes are `invalid_credentials`, `token_expired` and `token_reused`; the
first is always returned for a bad login so account existence is not revealed.

Unhandled exceptions log the stack trace server-side and return only the generic message. The
`X-Request-ID` response header is always present; a caller-supplied id is reused when it matches
`[A-Za-z0-9._:-]{1,64}`, otherwise a UUID is generated.

### Business endpoints (Phases 5–6)

All paths below are under `/api/v1`. Every endpoint except registration, login, refresh and the two
password-reset routes requires a Bearer access token. Every lead, note and activity query is scoped
to `organization_id` taken from the verified token, never from the request body. A resource in
another workspace is reported as `404`, so its existence is not leaked.

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/register` | Create a workspace and its owner; returns tokens |
| POST | `/auth/login` | Email + password → tokens; `401 invalid_credentials` |
| POST | `/auth/refresh` | Rotate the refresh token; reuse revokes the family |
| POST | `/auth/logout` | Revoke the current session, or all sessions |
| GET / PATCH | `/auth/me` | Read or rename the authenticated user |
| POST | `/auth/password/forgot` | Always `202`; no account enumeration |
| POST | `/auth/password/reset` | Single-use token, 30 minutes, revokes sessions |
| GET / PATCH | `/organizations/me` | Workspace profile plus `public_form_url` |
| GET / POST | `/leads` | List/search/filter/sort/paginate, or create |
| GET / PATCH / DELETE | `/leads/{lead_id}` | Detail with counts, update, soft delete |
| POST | `/leads/bulk` | `archive`, `restore`, `set_status`, `set_priority`, `assign` |
| GET / POST | `/leads/{lead_id}/notes` | Paginated notes, add note |
| PATCH / DELETE | `/notes/{note_id}` | Edit/delete a note (nested aliases also exist) |
| GET | `/leads/{lead_id}/activity` | Paginated activity feed, optional `type` CSV |
| GET / POST | `/follow-ups` | Bucket/owner/lead-scoped list with counts, or schedule |
| GET / PATCH | `/follow-ups/{follow_up_id}` | Read, reschedule or reassign a pending follow-up |
| POST | `/follow-ups/{follow_up_id}/complete` | Complete a pending follow-up (`204`) |
| POST | `/follow-ups/{follow_up_id}/cancel` | Cancel a pending follow-up (`204`) |
| POST | `/follow-ups/{follow_up_id}/reopen` | Reopen a completed follow-up (`204`) |
| GET | `/automations` | The five workspace workflows with last-run/24h counters |
| GET / PATCH | `/automations/{automation_id}` | Read, enable/disable or configure a workflow |
| GET | `/automations/{automation_id}/runs` | Run history for one workflow |
| GET | `/automation-runs` | Run history across workflows |
| GET | `/notifications` | In-app delivery records (`logged` / `failed`) |
| GET | `/meta/enums` | Canonical enum values for the frontend |
| GET | `/meta/owners` | Active workspace members, for owner filters and assignment |
| GET | `/dashboard/summary` | Non-deleted lead/conversion counts plus due and overdue follow-ups for `days` 7/30/90 |
| GET | `/dashboard/trends` | Zero-filled daily creation/conversion cohort points |
| GET | `/dashboard/sources` | Source distribution for leads created in the period |
| GET | `/dashboard/upcoming-follow-ups` | Pending follow-ups ordered by `due_at` |
| GET | `/dashboard/recent-activity` | Workspace-wide activity feed |
| GET | `/analytics/overview` | Period totals plus all-time, cohort and follow-up rates |
| GET | `/analytics/timeseries` | Created/converted buckets (`day`/`week`/`month`) |
| GET | `/analytics/breakdown` | Status, source or course distribution |
| GET | `/analytics/follow-ups` | Completion/cancellation/overdue counts and points |
| GET | `/ai/status` | Honest provider state, model and the four generation capabilities |
| GET | `/ai/suggestions` | Stored suggestions (optionally filtered by `lead_id`) |
| GET | `/ai/leads/{lead_id}/suggestions` | Stored suggestions for one lead |
| POST | `/ai/leads/{lead_id}/summary` | Generate a reviewable lead summary |
| POST | `/ai/leads/{lead_id}/insights` | Generate observations, risks and focus |
| POST | `/ai/leads/{lead_id}/reply-draft` | Generate a follow-up draft; optional `{tone}` |
| POST | `/ai/leads/{lead_id}/next-step` | Generate one next action with rationale |
| POST | `/ai/suggestions/{suggestion_id}/apply` | Apply a stored legacy categorisation/priority only |
| POST | `/ai/suggestions/{suggestion_id}/dismiss` | Dismiss any ready suggestion (`204`) |
| GET | `/public/forms/{form_key}` | Unauthenticated form metadata; no internal ids |
| POST | `/public/forms/{form_key}/enquiries` | Create or merge a public enquiry |
| POST | `/demo/reset` | Demo-only destructive clear; returns deleted counts |

Status transitions follow `DATABASE_SCHEMA.md §4`. `converted_at` is set when a lead enters
`converted` and cleared when it leaves; `last_contacted_at` is set on first contact or later. Manual
creation defaults `source` to `phone`, starts at `new`, and records one `lead_created` activity plus
one queued automation run per enabled `lead_created` automation. Status changes now also enqueue
`status_change_notification` runs for transitions listed in the workflow's `config.notify_on`.

Follow-up buckets (`today`/`overdue`/`upcoming`/`completed`) are computed in the organization's
timezone and returned with the page as `counts`. A new or rescheduled due date must be at least
`FOLLOW_UP_MIN_LEAD_MINUTES` in the future. Only one pending follow-up may exist per lead; the
database index and the service both enforce it and return `409 duplicate_pending_follow_up`.
Completing, cancelling or rescheduling a pending follow-up marks its queued/failed reminder runs
`skipped` with reason `completed`, `cancelled` or `rescheduled`.

### Dashboard, analytics and public enquiries

Dashboard and analytics values are computed per request from `leads`, `follow_ups` and `activity`;
there is no metrics table, cache or seeded numbers. Dates are local calendar dates in the
organization's timezone and convert to aware UTC bounds in one helper
(`app/services/timeframes.py`). Dashboard `days` accepts 7, 30 or 90; anything else is
`400 bad_request`. Analytics uses an inclusive `from`/`to` pair and rejects an inverted range.
Conversion rates use the documented denominators, including the all-time and cohort split.

The public form is unauthenticated and keyed by `organizations.public_form_key`. Responses expose
only the display name, course suggestions and intro. Submissions require an email or phone; a filled
honeypot returns a plausible `201` receipt and writes nothing. A matching non-deleted lead (same
normalised email or phone within 90 days) is merged: `enquiry_count` rises, a `duplicate_enquiry`
activity is appended and `duplicate: true` is returned without a second lead. The duplicate never
rewrites the stored message, course interest or contact fields; the new values are kept in the
activity metadata for a human to review. Genuinely new leads queue `lead_created` automation runs,
whose delivery uses the configured provider. Rate limiting happens before validation.

Demo reset requires `organization.is_demo`. It deletes leads (with cascading notes/follow-ups),
activity, automation runs and notifications in one transaction and returns the deleted counts. It
does not reseed data: the previous Phase 3 mock numbers are not recreated, and the UI labels the
action as a clear rather than a restore.

AI generation is provider-gated. `/ai/status` reports `enabled=true` only when `AI_ENABLED=true`,
`AI_PROVIDER=gemini` and `GEMINI_API_KEY` is non-empty; any other state returns a specific reason
with null provider/model. The four generation endpoints (`summary`, `insights`, `reply-draft`,
`next-step`) build a bounded prompt from stored lead fields, call Gemini through
`app/ai/gemini.py`, validate the JSON against a per-kind Pydantic model, and store a `ready`
suggestion. The lead record is wrapped and escaped as untrusted data, invented contact details are
rejected, identical input is cached for 24 hours, and the API key travels in the
`x-goog-api-key` header and is never logged.

Failures map to `503 ai_unavailable` (disabled/missing/invalid key), `429 ai_quota_exceeded`,
`504 ai_timeout`, `503 ai_provider_error` (5xx/network) and `502 ai_invalid_response` (empty,
malformed, over-long, wrong shape or invented contact details). Only the last case stores a
`status='failed'` audit row. Generation never mutates a lead or sends anything. The four Phase 8
kinds are reference-only for apply; stored legacy `categorization`/`priority` rows remain
applicable, and every ready suggestion can be dismissed. No external AI call happens in tests:
they inject a fake provider or fake HTTP transport.

### Automation execution and scheduler

Runs use the canonical Phase 4 states `queued`, `running`, `succeeded`, `failed` and `skipped`.
The phase brief's "pending/completed" wording maps to `queued`/`succeeded`.

- Each tick runs `recover_stale_runs`, drains due follow-up reminders, detects inactive leads,
  prunes old rate-limit events, applies the configured retention purge, then executes a batch of
  runs. Jobs are isolated: one failing job logs and the rest still run.
- A run is claimed with a conditional `UPDATE ... WHERE status='queued'` that increments
  `attempt_count`; only one worker can win, and the loser returns `already_claimed`. The session is
  expired after the claim so the executor reads the post-claim row rather than stale identity-map
  values.
- Delivery happens through the provider abstraction. With no provider configured,
  `RecordedOnlyProvider` writes a notification row with `status='logged'`,
  `provider='recorded_only'`, plus an activity, and transmits nothing. With
  `EMAIL_PROVIDER=brevo` and credentials, `BrevoEmailProvider` performs the HTTPS call and records
  `status='sent'` only after a 2xx response.
- Before a real send, the engine checks the workspace/global suppression list and three additive
  daily caps (recipient, workspace, global). A suppressed or capped run is skipped with reason
  `recipient_suppressed` or `email_rate_limited`, records a `suppressed` notification and is not
  retried.
- Provider errors store a `failed` notification. Definite transient failures (429, 5xx, 408, 425)
  retry after 1, 5 and 25 minutes (max `AUTOMATION_MAX_ATTEMPTS`); other 4xx responses are terminal.
  Ambiguous post-send failures (timeout, connection reset, unreadable 2xx response) are never
  retried automatically because that could send a duplicate; the row says delivery status is
  unknown. A readable 2xx response is recorded as sent even if its body is malformed.
- Idempotency keys are derived server-side from the automation, lead and trigger context (for
  reminders, the follow-up and due timestamp). Replaying an event returns the existing run instead
  of creating a second one.
- `status_change_notification` runs are enqueued only when the workflow is enabled and its
  `config.notify_on` contains the target status. Each transition gets a unique `transition_id`.
- Inactive-lead detection creates a follow-up assigned to the lead's owner (unassigned if the lead
  has no owner) and an owner notification. At execution time it skips with `not_inactive` if the
  lead became active, or `existing_pending_follow_up` if another pending follow-up exists.
- Follow-up reminders skip with `follow_up_closed` if the follow-up is no longer pending.
- The scheduler is one in-process asyncio task started in the FastAPI lifespan. Startup/shutdown are
  idempotent, ticks run blocking DB work in a thread, and a crashing tick is logged without killing
  the loop. Tests disable it and call `tick_once()` or `process_tick()` directly.
- For free-tier hosts that sleep when idle, `POST /api/v1/internal/scheduler/tick` runs one tick
  when called with the configured `X-Scheduler-Token` (the prepared GitHub Actions workflow is the
  external caller). It returns 404 when no token is configured, 401 on a missing/wrong token, and
  the same counters as an in-process tick. It reuses the identical idempotent engine so repeated or
  delayed calls cannot double-execute runs. Best-effort timeliness limits are documented in
  `docs/DEPLOYMENT.md`.

---

## 8. Testing

From `backend\`:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Current result: **200 passed** in about 29 seconds, with one third-party Starlette/httpx
deprecation warning.

Coverage:

| Area | Tests |
|---|---|
| Settings defaults, production guards, URL/origin/timezone validation | 19 |
| App factory, docs/OpenAPI, health/readiness (including the 503 path), error envelopes, request IDs, CORS, DB dependency | 17 |
| Engine/session behaviour, UTC round trips, SQLite foreign keys, transaction scope, explicit schema helpers | 10 |
| All 13 models, defaults, checks, unique constraints, cascades, detached relationships | 16 |
| Pydantic contracts, normalisation, password rules, metadata alias, pagination bounds | 26 |
| Rate limiter window, blocking, buckets, pruning, hashing | 7 |
| Alembic upgrade/downgrade/upgrade and ORM column parity | 2 |
| Security primitives: Argon2id, dummy verification, JWT expiry/tampering, opaque tokens, HMAC | 7 |
| Auth API: registration provisioning, duplicate/validation failures, login, disabled accounts, protected routes, expired/revoked tokens, refresh rotation/reuse, logout, password reset, rate limits | 23 |
| Lead API: create side effects, duplicate override, search/filter/sort/pagination, status machine, soft delete, bulk partial success, cross-org isolation, notes CRUD, activity | 18 |
| Organization/meta API: profile read/update, IANA validation, cross-workspace isolation, enum contract | 7 |
| Follow-up API: lifecycle, buckets/counts, owner/lead filters, duplicate pending, reminder skip, isolation, auth | 11 |
| Automation API: seeded workflows, enable/disable, config validation, run history, notifications, idempotent ticks, isolation | 16 |
| Automation engine: success/skip, HTML escaping, retries, terminal failures, concurrent claim, status-change/reminder/inactive execution | 12 |
| Scheduler: disabled no-op, idempotent start/stop, lifespan, tick execution, job isolation, stale recovery | 9 |

Each database test copies a migrated template file, so tests are isolated and fast while still
using the real migration.

---

## 9. Security decisions (Phases 4–6)

- No credentials in code; only `.env`, which is ignored.
- Production rejects `DEBUG=true`, placeholder/short JWT secrets, placeholder/short scheduler
  tokens, SQLite database URLs and non-HTTPS CSV origins at startup.
- CORS allows only exact configured origin(s), never `*`, wildcards or credentialed requests.
- Security headers are added to every response: `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`,
  `Cross-Origin-Opener-Policy: same-origin`, `Cache-Control: no-store` for `/api/*`, and HSTS in
  production.
- Swagger/ReDoc/OpenAPI are hidden in production by default (`EXPOSE_API_DOCS=false`).
- Database URLs are logged with password and query redacted; secrets and reset tokens are never
  written to logs in production.
- The external scheduler trigger uses a separate shared token, constant-time comparison, 404 while
  unconfigured and 401 otherwise; it never accepts user bearer auth as a substitute.
- Errors never expose stack traces, SQL or internal paths.
- Request ids are validated before being echoed.
- Passwords are hashed with Argon2id (64 MiB, t=3, p=4). The plaintext and hash never leave the
  service layer; hashes are not part of any response schema.
- Login verifies a fixed dummy hash for unknown emails, so email enumeration through response time
  is impractical.
- Access tokens are HS256 JWTs with `sub`, `org`, `role`, `sid`, `jti`, `type`, `iat` and `exp`.
  The secret comes only from settings.
- Refresh and reset tokens are 256-bit opaque values. Only their SHA-256 hashes are stored.
- Every authenticated request checks the token signature, expiry, user active state, workspace
  match and that the session row is neither revoked nor expired. Logout and password reset
  therefore invalidate access immediately.
- Refresh rotation reuses `family_id`; presenting a rotated/revoked token revokes the whole family
  and returns `401 token_reused`.
- `organization_id` is always taken from the verified token. It is not writable on any request
  schema (`extra="forbid"`), and cross-workspace resources return `404`.
- Password reset is enumeration-safe (`202` for known and unknown emails), single-use, expires in
  30 minutes, and invalidates earlier unused tokens and all sessions on success.
- Rate limits are database-backed sliding windows: register 5/hour/IP, login 10/15 min per
  IP+email, forgot 3/hour/email, refresh 60/hour/family and 600/hour/authenticated user. AI
  generation additionally enforces per-user (10/hour), per-workspace (30/day) and global
  (100/day) buckets; all three are consumed atomically in one locked transaction. PostgreSQL uses
  a transaction-scoped advisory lock and SQLite uses `BEGIN IMMEDIATE` before counting, so the
  count-then-insert race cannot over-admit concurrent requests.
- The rate-limit primitive hashes email/IP identifiers before they become bucket keys.
- Lead deletion is a soft delete. Duplicate email/phone detection applies across non-deleted,
  non-archived leads and can be overridden explicitly with `?allow_duplicate=true`.
- Status transitions are validated server-side; `converted_at` and `last_contacted_at` are derived
  by the service, not accepted from clients.
- Notes may only be edited or deleted by their author or the workspace owner.
- Every follow-up, automation, run and notification query is tenant-scoped; another workspace's id
  returns `404`.
- Follow-up assignment validates that the assignee is an active user in the same workspace. The
  request body can never set `organization_id`, `status`, `completed_at` or actor fields.
- Duplicate pending follow-ups are blocked by both a service check and a database partial unique
  index, so two concurrent requests cannot both succeed.
- Automation `key`, `trigger` and `action_type` are immutable; only `is_enabled` and the validated
  `config` can change. Configuration is checked against the per-key contract and template-variable
  allow-list.
- Template values are HTML-escaped before interpolation, so a lead name cannot inject markup into a
  notification body.
- Runs are claimed atomically and idempotency keys are generated server-side; clients cannot force
  duplicate execution or supply keys. `POST /leads` and the public enquiry endpoint additionally
  accept a client `Idempotency-Key`; a replay returns the stored response with
  `Idempotent-Replay: true`, and a reserved-but-unfinished key returns `409`.
- Notification recipients are resolved server-side from the lead or workspace owner. The API only
  reports `sent` after a provider 2xx; recorded-only mode is reported as `logged`, and suppression or
  a cap is reported as `suppressed`.
- Rate-limit client addresses come from the configured trusted proxy hops, never from an
  unvalidated leftmost `X-Forwarded-For`. Request bodies have a general 64 KiB ceiling and a 16 KiB
  public-form ceiling.
- The scheduler purges soft-deleted leads, stale sessions/reset tokens, old activities,
  notifications, runs and AI suggestions on a configurable schedule. `DATA_RETENTION_ENABLED=false`
  is an explicit forensic hold.

---

## 10. Out of scope until later phases

- Seeding a demo workspace with sample records (not implemented; `/demo/reset` only clears)
- Live provider deployment and Neon provisioning (owner action required; prepared in Phase 10)
- Automated backups (not implemented; see `docs/BACKUP_AND_RECOVERY.md`)

Known Phase 7 limitations:

- The frontend talks to `/api/v1` over CORS from `FRONTEND_ORIGIN`; there is no same-origin reverse
  proxy in development.
- Access tokens live in memory and the session (including the refresh token) is persisted in
  `localStorage`; HttpOnly cookie sessions are not part of v1.
- Password-reset emails are not sent. In development the link is written to the backend log; the
  UI states this explicitly.
- Demo reset clears the workspace but does not reseed it.
- The production JavaScript bundle is a single ~1 MB chunk; route-level code splitting is
  deferred.

Known Phase 6 limitations that still apply:

- With no provider configured, delivery is recorded only (`status='logged'`,
  `provider='recorded_only'`) and no network call is made. Configuring `EMAIL_PROVIDER=brevo` with a
  key and verified sender enables real transmission; suppression and daily caps still apply.
- The notification table doubles as the in-app feed; read/unread state is not implemented.
- On the free Render service the in-process scheduler sleeps with the service (spin-down after
  15 minutes idle). The prepared external trigger is best effort, not a delivery guarantee.
- The scheduler is single-process and in-process. Running multiple API workers would start one
  scheduler per process; the atomic claim prevents double execution, but a dedicated worker or
  leader election is needed before horizontal scaling.
- Only the `owner` role exists, so automation recipients fall back to the active owner email.
- Retries cover transient provider failures only; there is no dead-letter queue or manual retry
  endpoint.
- Soft-deleted rows and old run/notification history are not purged automatically.

Known Phase 5 limitations that still apply:

- Only the `owner` role exists in v1; teammate/member roles are schema-ready but no invitation or
  non-owner login flow exists yet.
- Password-reset links are logged to the development console until an email provider is configured.
- Old access tokens stop working as soon as their session is rotated or revoked. Clients must use
  the access token returned by the refresh response.

---

## 11. Troubleshooting

**`Database schema is missing 13 table(s)` on startup**
Run `.\.venv\Scripts\alembic.exe upgrade head` from `backend/`. This is a warning, not a crash:
health still answers, readiness still works, but API queries will fail until the schema exists.

**`sqlite3.OperationalError: unable to open database file`**
The `data` directory is created automatically for SQLite URLs. Check that the configured
`DATABASE_URL` points to a writable location.

**`Invalid value for JWT_SECRET_KEY` on startup**
`APP_ENV=production` is set with the template secret. Generate one:

```powershell
backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

**Port 8000 already in use**
`--port 8001` for Uvicorn and set `VITE_API_BASE_URL=http://localhost:8001` in
`frontend/.env.local`. The client appends `/api/v1` itself.

**`Activate.ps1 cannot be loaded`**
This guide never requires activation; use `.\.venv\Scripts\python.exe` directly. If you prefer
activation, see `docs/SETUP.md`.

**Starlette deprecation warning about `httpx`**
FastAPI 0.166 / Starlette currently emit a test-client deprecation notice for `httpx`. It does
not affect application behaviour or test results; the suite passes with 1 warning. Revisit when
Starlette's recommended test client (`httpx2`) becomes part of the pinned stack.

---

## 12. Phase 4 verification record

| Check | Result |
|---|---|
| `ruff check .` | Pass — no findings |
| `python -m pytest` | **97 passed**, 1 third-party deprecation warning |
| Migration round trip | `upgrade head` → `downgrade base` → `upgrade head`, 13 tables each time |
| Uvicorn startup | `Application startup complete` on `127.0.0.1:8000` |
| `/health` | `200 {"status":"ok","version":"0.1.0","time":"..."}` |
| `/health/ready` | `200 {"status":"ok","database":"ok"}` |
| `/api/docs` | `200 text/html` |
| `/api/openapi.json` | `200`, title `LeadFlow AI API`, version `0.1.0`, paths `/health`, `/health/ready` |
| Unknown `/api/v1/*` route | `404` with the standard envelope and a request id |
| CORS preflight | `200` with `Access-Control-Allow-Origin: http://localhost:5173` |

No paid services, no external calls and no Git commit were made in this phase.

---

## 13. Phase 5 verification record

| Check | Result |
|---|---|
| `ruff check .` | Pass — no findings |
| `python -m pytest` | **152 passed**, 1 third-party deprecation warning |
| Migration round trip | `upgrade head` → `downgrade base` → `upgrade head`, 13 business tables + `alembic_version` |
| Uvicorn startup | `Application startup complete` on `127.0.0.1:8010` |
| Register → login-equivalent `/auth/me` | `200`, workspace and owner returned, password/hash absent |
| Lead create | `201`, phone normalised to `+919876543210`, source `phone`, status `new` |
| Note create | `201`, note attached to the lead |
| Lead list/search | `200`, `total = 1` for `q=smoke` |
| Refresh rotation | `200`, new refresh token; the previous access token returned `401` |
| Organization profile | `200`, absolute `public_form_url` |
| Metadata | `200`, six lead statuses |
| Swagger | `GET /api/docs` → `200 text/html` |
| OpenAPI | `200`, title `LeadFlow AI API`, version `0.1.0`, 18 paths, all 7 auth paths present |

The real-HTTP smoke test ran against a freshly migrated temporary SQLite database. No paid services,
no external calls and no Git commit were made in this phase.

---

## 14. Phase 6 verification record

| Check | Result |
|---|---|
| `ruff check .` | Pass — no findings |
| `python -m pytest -q` | **200 passed**, 1 third-party deprecation warning |
| Migration round trip | `upgrade head` → `downgrade base` → `upgrade head`; 13 business tables + `alembic_version` each time; `0002` applied and reverted cleanly |
| `alembic check` | `No new upgrade operations detected.` |
| Uvicorn startup | `Application startup complete` on `127.0.0.1:8021`; log line `Automation scheduler started (poll=2s, batch=25)` |
| Scheduler shutdown | Stopped with the lifespan; no orphan task |
| Register + lead create | `201`; two `lead_created` runs queued (one per enabled default workflow) |
| Scheduler execution | With `SCHEDULER_POLL_SECONDS=2`, both runs became `succeeded` without a manual tick |
| Notification records | `total=2`, both `status=logged`, `provider=recorded_only` (smoke run had no provider configured) |
| Follow-up create | `201`; due date 2 hours ahead appears in the `today` bucket/count for the org timezone |
| Follow-up complete | `204`; the follow-up then appears under `scope=completed` |
| Automations list | `200`, five workflows, two enabled by default |
| `/api/docs` | `200 text/html` |
| `/api/openapi.json` | `200`, title `LeadFlow AI API`, version `0.1.0`, **28 paths** including `/api/v1/follow-ups`, `/automations`, `/automation-runs` and `/notifications` |

The real-HTTP smoke test ran against a freshly migrated temporary SQLite database with the scheduler
enabled and a 2-second poll. No paid services, no external calls and no Git commit were made in this
phase.

---

## 15. Phase 7 verification record

| Check | Result |
|---|---|
| `ruff check app tests` | Pass — no findings |
| `python -m pytest -q` | **218 passed**, 1 third-party deprecation warning (Phase 6 baseline 200 + 18 new) |
| Migration round trip / `alembic check` | No model changes in Phase 7; `No new upgrade operations detected.` |
| `/api/openapi.json` | `200`, **50 paths**, including dashboard, analytics, AI, public form, demo and `/meta/owners` |
| Live HTTP flow (isolated DB, Uvicorn) | **43 checks passed**: register/duplicate/login/me/refresh, lead create/search/filter/sort/update, note + activity pagination, follow-up create/bucket/complete, automations/runs/notifications, dashboard (5), analytics (4), public form GET/submit/merge, AI status + `503`, demo reset `403`/`200`, logout and post-logout `401`, wrong-password `401` |
| Frontend `npm run typecheck` | Pass |
| Frontend `npm test -- --run` | **56 passed** across 11 files (50 page/component + 6 adapter tests) |
| Frontend `npm run build` | Pass; one ~1 MB chunk warning |

The new backend tests cover dashboard/analytics aggregates against a frozen clock, owner listing,
the public form (isolation, honeypot, duplicate merge, validation, rate limit), AI honesty and demo
reset scoping. The frontend adapter tests cover the `/api/v1` prefix, bearer headers, single-flight
refresh rotation, non-retry of rejected logins, session expiry and paged unwrapping.

No paid services, no external calls and no Git commit were made in this phase.

---

## 16. Phase 8 verification record

| Check | Result |
|---|---|
| `ruff check app tests` | Pass — no findings |
| `python -m pytest -q` | **262 passed**, 1 third-party deprecation warning (Phase 7 baseline 218 + 44 new) |
| Dev database migration | `0001_initial_schema` → `0003_phase8_ai_kinds` applied; `alembic check` → `No new upgrade operations detected.` |
| `/api/openapi.json` | **50 paths** (legacy `categorize`/`priority` generation removed; `insights`/`next-step` added) |
| Live HTTP flow (isolated DB, Uvicorn, no key) | **16 checks passed**: honest disabled status with four capabilities, all four generation paths `503 ai_unavailable`, zero stored rows, cross-workspace `404` |
| Frontend `npm run typecheck` | Pass |
| Frontend `npm test -- --run` | **62 passed** across 12 files (Phase 7 baseline 56 + 6) |
| Frontend `npm run build` | Pass; one ~1 MB chunk warning; `dist/` contains no Gemini key or `AI_ENABLED` string |
| Live Gemini call | **Not performed** — no key was used; the adapter was tested only with an injected transport |

The 44 new backend tests cover the four capabilities, strict output validation (bad JSON, fenced
text, missing/extra keys, over-long, empty, safety refusal, invented contact details), prompt
injection escaping, caching, tone handling, quota/timeout/5xx/invalid-key mapping, key redaction,
organization isolation, reference-only apply rules and legacy apply/dismiss behaviour. The six new
frontend tests cover capability path mapping, tone bodies, plain-text rendering (no HTML), copy
output and the Apply restriction. No real provider call or Git commit was made in this phase.

---

## 17. Phase 10 verification record

| Check | Result |
|---|---|
| `ruff check app tests` | Pass — no findings |
| `python -m pytest -q` | **287 passed**, 1 third-party deprecation warning (Phase 9 baseline 268 + 19 new Phase 10 tests) |
| PostgreSQL 17 Alembic (`upgrade head`, `current`, `check`, `downgrade base`, re-upgrade) | Pass on fresh local Docker PostgreSQL database. Fixed a production-only defect: revision ID `0002_phase6_pending_follow_up_unique` (36 chars) exceeded Alembic's default `alembic_version.version_num VARCHAR(32)`; renamed to `0002_pending_follow_up_unique` and added a length regression test |
| PostgreSQL production-mode API smoke (`tests/phase10_postgresql.py`) | **42 checks passed**: schema/tables, docs hidden, security headers + HSTS, no-store, CORS allow/deny/preflight, auth/refresh rotation/reuse, tenant isolation, public enquiry, dashboard/analytics, scheduler trigger 401/200/idempotent replay, logout/revocation |
| `pg_dump` / `pg_restore` drill on local PostgreSQL 17 | Pass: restored row counts (`organizations=2`, `users=2`, `leads=2`, `lead_notes=1`, `automation_runs=4`, `notifications=4`, Alembic head `0003_phase8_ai_kinds`) matched source |
| Dependencies/audits | `psycopg[binary]==3.3.10` added; `pip-audit` reports no known vulnerabilities; frontend `npm audit` 0 vulnerabilities |
| Coverage (`app/` scope) | **94%** (4,570 statements, 257 missed), preserved from Phase 9 |
| Live Render/Neon deployment | **Not performed / Not verified** — requires owner accounts and secrets |

New backend coverage includes production config guards (SQLite/HTTP/wildcard/short tokens,
redacted URLs, driver normalisation), security headers, hidden docs in production, the scheduler
trigger auth/unconfigured/idempotency, and the revision-ID length regression. No secret values or
production credentials were used or committed.
