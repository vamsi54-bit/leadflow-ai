# API Specification — LeadFlow AI

**Status:** Living specification; current through Phase 10 (deployment hardening)
**Version:** 1.0 (API `v1`)
**Last updated:** 2026-12-15
**Base URL (development):** `http://localhost:8000/api/v1`
**Base URL (production):** `https://<render-service>.onrender.com/api/v1`
**Interactive docs:** `/api/docs` (Swagger), `/api/redoc`, `/api/openapi.json` — enabled outside
production; hidden by default when `APP_ENV=production` unless `EXPOSE_API_DOCS=true`

This is the human contract. FastAPI will generate OpenAPI from the same Pydantic models used to
validate requests, so the generated schema and this document must not diverge; Phase 9 adds a test
that asserts every path here exists in the generated schema.

---

## 1. Conventions

### 1.1 Requests

| Topic | Rule |
|---|---|
| Content type | `application/json` for writes; `?` query params for reads |
| Naming | `snake_case` keys everywhere |
| IDs | UUIDv4 strings |
| Timestamps | ISO-8601 UTC, e.g. `2026-12-07T09:15:00Z`. Responses never contain local time |
| Dates (filters) | `YYYY-MM-DD`, interpreted in the organization's timezone |
| Auth | `Authorization: Bearer <access_token>` on every path except `/health`, `/public/*`, `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/password/*` and the separate-token `/internal/scheduler/tick` |
| Size limit | Request bodies capped at 64 KB; `message` fields capped at 2000 chars |
| Tracing | Every response carries `X-Request-ID`; errors echo it in the body |

### 1.2 Success shapes

Single resource: the object.
Collection: `{ "items": [...], "page": 1, "page_size": 25, "total": 128, "total_pages": 6 }`.
Mutation with no payload: `204 No Content`.
Creation: `201` with the created object.

### 1.3 Error envelope

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request body is invalid.",
    "details": [{ "field": "email", "issue": "Enter a valid email address." }],
    "request_id": "8f2c1a44-1c6b-4c1e-9a0e-2f7b7f9e1d33"
  }
}
```

`message` is safe for end users. It never contains stack traces, SQL, file paths or provider
credentials.

### 1.4 Error codes

| HTTP | `code` | When |
|---|---|---|
| 400 | `bad_request` | Malformed body, unusable query combination |
| 401 | `unauthorized` | Missing or malformed token |
| 401 | `token_expired` | Access token past `exp` — client should refresh |
| 401 | `invalid_credentials` | Wrong email or password (deliberately identical for both) |
| 401 | `token_reused` | Refresh token reuse detected; family revoked |
| 403 | `forbidden` | Authenticated but not permitted (e.g. demo reset on a real workspace) |
| 404 | `not_found` | Missing resource **or** resource in another workspace |
| 409 | `conflict` | Uniqueness violation |
| 409 | `invalid_transition` | Lead/follow-up state change not allowed |
| 409 | `duplicate_pending_follow_up` | A second pending follow-up already exists |
| 409 | `automation_not_applicable` | Applying a reference-only AI suggestion, or one already decided |
| 422 | `validation_error` | Field-level validation failure, with `details` |
| 422 | `unsupported_filter` | Unknown `sort`, `status`, `scope` or `dimension` value |
| 429 | `rate_limited` | Too many requests; includes `Retry-After` |
| 429 | `ai_quota_exceeded` | AI provider quota exhausted |
| 500 | `internal_error` | Unexpected failure; correlation id only |
| 502 | `ai_invalid_response` | Model output was empty, malformed, over-long or failed validation |
| 503 | `ai_provider_error` | AI provider 5xx or network failure |
| 503 | `ai_unavailable` | AI disabled, unsupported provider, or rejected/missing key |
| 503 | `service_unavailable` | Database or dependency unavailable |
| 504 | `ai_timeout` | The AI provider exceeded `AI_REQUEST_TIMEOUT_SECONDS` |

### 1.5 Pagination, sorting, filtering

- `page` (default 1, min 1), `page_size` (default 25, max 100).
- `sort=<field>:<asc|desc>`. Whitelisted fields are listed per endpoint. Default sorts are stated
  per endpoint.
- Unknown filter values return `422 unsupported_filter` rather than being ignored — silent
  ignoring produces wrong dashboards.

### 1.6 Idempotency

`POST /leads` and `POST /public/forms/{key}/enquiries` accept an optional
`Idempotency-Key` header (1–128 letters, digits, dots, colons, underscores or hyphens). Replaying
the same key from the same workspace with the same body returns the original `201` body with
`Idempotent-Replay: true` instead of creating a second lead or enquiry. Reusing a key with a
different body returns `409 conflict`; a request that is still in progress also returns `409`.
Keys are retained for 24 hours by default (`IDEMPOTENCY_TTL_HOURS`).

Automation idempotency is internal and not exposed.

### 1.7 Rate limits

| Endpoint | Limit | Bucket |
|---|---|---|
| `POST /public/forms/{key}/enquiries` | 5 / hour | client IP |
| `GET /public/forms/{key}` | 120 / hour | client IP + form key |
| Same enquiry, per identifier | 3 / hour | normalised email+phone |
| `POST /auth/login` | 10 / 15 min | IP + email |
| `POST /auth/register` | 5 / hour | IP |
| `POST /auth/password/forgot` | 3 / hour | email |
| `POST /auth/refresh` | 60 / hour | session family |
| `POST /ai/**` | 10 / hour | user |
| `POST /ai/**` | 30 / rolling 24 h | workspace |
| `POST /ai/**` | 100 / rolling 24 h | global |
| All authenticated endpoints | 600 / hour | user |

Exceeding a limit returns `429 rate_limited` with `Retry-After` seconds and
`X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset` headers. The public-form IP and
identifier buckets are additive and consumed atomically, so a rejected request spends neither. The
client address is taken from `X-Forwarded-For` only up to `TRUSTED_PROXY_HOPS` (1 on Render);
otherwise the header is ignored. The three AI limits are
additive and enforced atomically: if any bucket is full, the request is rejected and none of the
buckets is charged. Limits are configurable with `AI_RATE_LIMIT_PER_USER_PER_HOUR` (default 10),
`AI_RATE_LIMIT_PER_WORKSPACE_PER_DAY` (default 30) and `AI_RATE_LIMIT_GLOBAL_PER_DAY` (default 100).

---

## 2. Resources

### 2.1 `Lead`

```json
{
  "id": "b0c1d2e3-0000-4000-8000-000000000001",
  "name": "Riya Sharma",
  "email": "riya.sharma@example.com",
  "phone": "+919876543210",
  "course_interest": "JEE Advanced",
  "preferred_contact_method": "whatsapp",
  "message": "Looking for weekend batches starting January.",
  "source": "website_form",
  "status": "new",
  "priority": "high",
  "owner_id": "c1d2e3f4-0000-4000-8000-000000000002",
  "owner_name": "Demo Owner",
  "enquiry_count": 1,
  "next_follow_up_at": "2026-12-08T05:30:00Z",
  "last_contacted_at": null,
  "last_activity_at": "2026-12-07T09:15:00Z",
  "converted_at": null,
  "created_at": "2026-12-07T09:15:00Z",
  "updated_at": "2026-12-07T09:15:00Z"
}
```

`next_follow_up_at` and `owner_name` are computed. Fields from `DATABASE_SCHEMA.md` that are never
exposed: `organization_id`, `deleted_at` (deleted leads simply do not appear).

### 2.2 `FollowUp`

```json
{
  "id": "d2e3f4a5-0000-4000-8000-000000000003",
  "lead_id": "b0c1d2e3-0000-4000-8000-000000000001",
  "lead_name": "Riya Sharma",
  "assigned_to": "c1d2e3f4-0000-4000-8000-000000000002",
  "assigned_to_name": "Demo Owner",
  "notes": "Call about fee structure.",
  "due_at": "2026-12-08T05:30:00Z",
  "status": "pending",
  "is_overdue": false,
  "completed_at": null,
  "created_at": "2026-12-07T09:16:00Z",
  "updated_at": "2026-12-07T09:16:00Z"
}
```

`is_overdue` is computed server-side from `due_at` and the current instant.

### 2.3 `Activity`

```json
{
  "id": "e3f4a5b6-0000-4000-8000-000000000004",
  "lead_id": "b0c1d2e3-0000-4000-8000-000000000001",
  "actor": { "type": "user", "user_id": "c1d2e3f4-...", "label": "Demo Owner" },
  "type": "status_changed",
  "summary": "Status changed from New to Contacted",
  "metadata": { "from": "new", "to": "contacted" },
  "created_at": "2026-12-07T10:02:00Z"
}
```

`actor.type` is one of `user`, `system`, `automation`, `ai`. `actor.user_id` is present only for
`user`; `actor.label` always carries something displayable.

### 2.4 `Automation`

```json
{
  "id": "f4a5b6c7-0000-4000-8000-000000000005",
  "key": "new_lead_acknowledgement",
  "name": "Acknowledge new enquiries",
  "description": "Emails the enquiry a confirmation within a minute of arrival.",
  "trigger": "lead_created",
  "action_type": "send_email",
  "config": { "subject_template": "We received your enquiry", "body_template": "Hi {{lead_name}}, ..." },
  "is_enabled": true,
  "last_run": { "status": "succeeded", "at": "2026-12-07T09:15:04Z" },
  "runs_last_24h": { "succeeded": 12, "failed": 0, "skipped": 1 },
  "updated_at": "2026-12-01T08:00:00Z"
}
```

### 2.5 `AutomationRun`

```json
{
  "id": "a5b6c7d8-0000-4000-8000-000000000006",
  "automation_id": "f4a5b6c7-...",
  "automation_name": "Acknowledge new enquiries",
  "lead_id": "b0c1d2e3-...",
  "lead_name": "Riya Sharma",
  "trigger": "lead_created",
  "status": "succeeded",
  "attempt_count": 1,
  "skip_reason": null,
  "error_code": null,
  "error_message": null,
  "started_at": "2026-12-07T09:15:03Z",
  "finished_at": "2026-12-07T09:15:04Z",
  "created_at": "2026-12-07T09:15:03Z"
}
```

`status` is one of `queued`, `running`, `succeeded`, `failed`, `skipped` (canonical
`RUN_STATUS`). A `queued` run is either waiting for the executor or scheduled for a retry once
`scheduled_for` passes; `skipped` always carries a `skip_reason`.

### 2.6 `Notification`

```json
{
  "id": "b6c7d8e9-0000-4000-8000-000000000007",
  "lead_id": "b0c1d2e3-...",
  "automation_run_id": "a5b6c7d8-...",
  "channel": "email",
  "recipient": "riya.sharma@example.com",
  "subject": "We received your enquiry",
  "status": "logged",
  "provider": "recorded_only",
  "error_message": null,
  "sent_at": null,
  "created_at": "2026-12-07T09:15:04Z"
}
```

`status` is one of `queued`, `sent`, `failed`, `suppressed`, `logged`.

With no provider configured, delivery is **recorded only**: `status` is `logged` and `provider` is
`recorded_only`. The UI renders this as "Recorded only — email provider not configured", never as
delivered. With `EMAIL_PROVIDER=brevo` and credentials, a real send records `sent` only after a
provider 2xx. `suppressed` means the send was deliberately skipped — recipient missing, lead
archived, rule disabled, recipient on the workspace/global suppression list, or a daily
recipient/workspace/global cap reached — and the run's `skip_reason` carries the specific reason.
`failed` carries the provider error message and `sent_at` remains `null`. Ambiguous post-send
failures are recorded as failed and not retried automatically, to avoid duplicate delivery.

### 2.7 `AISuggestion`

```json
{
  "id": "c7d8e9f0-0000-4000-8000-000000000008",
  "lead_id": "b0c1d2e3-...",
  "kind": "summary",
  "status": "ready",
  "provider": "gemini",
  "model": "gemini-2.0-flash",
  "content": { "summary": "...", "key_points": ["..."], "next_step": "..." },
  "latency_ms": 812,
  "cached": false,
  "disclaimer": "AI-generated suggestion. Review before acting.",
  "created_at": "2026-12-07T10:05:00Z"
}
```

---

## 3. Endpoints

### 3.1 Health

| Method | Path | Auth | Response |
|---|---|---|---|
| GET | `/health` | — | `{ "status": "ok", "version": "0.1.0", "time": "..." }` |
| GET | `/health/ready` | — | `{ "status": "ok", "database": "ok" }` or `503 service_unavailable` |

**GET `/health`** — process liveness only, no database access.

**GET `/health/ready`** — executes `SELECT 1` so a broken database is visible without pretending the
service is healthy.

### 3.2 Metadata

**GET `/meta/enums`** — auth required.

```json
{
  "lead_status": ["new", "contacted", "qualified", "converted", "lost", "archived"],
  "lead_priority": ["low", "medium", "high", "urgent"],
  "lead_source": ["website_form", "referral", "walk_in", "phone", "whatsapp", "social", "event", "other"],
  "contact_method": ["email", "phone", "whatsapp", "sms"],
  "course_suggestions": ["JEE", "NEET", "IELTS", "Foundation", "General enquiry"],
  "follow_up_status": ["pending", "completed", "cancelled"]
}
```

Why it exists: the frontend must not hardcode enum lists in three places. `course_suggestions` is a
static helper list; `course_interest` remains free text so an institute can type any course.

**GET `/meta/owners`** — auth required. Active workspace members as `{id, name, email, role}`,
ordered by name; feeds owner filters and assignment selects. Never includes another workspace.

### 3.3 Authentication

**POST `/auth/register`** — public, 5/hour/IP.

```json
{ "name": "Asha Verma", "email": "asha@example.com", "password": "…", "organization_name": "Verma Academy" }
```

Rules: password 10–128 chars, at least one letter and one digit; email normalised to lowercase;
organization auto-created with `is_demo=false`, a generated `slug` and `public_form_key`; the user
becomes `owner`; default automations are created **disabled** except
`new_lead_acknowledgement` and `owner_new_lead_alert` (enabled, but they only log until an email
provider exists).

`201`:

```json
{
  "access_token": "…", "refresh_token": "…", "token_type": "bearer", "expires_in": 3600,
  "user": { "id": "…", "name": "Asha Verma", "email": "asha@example.com", "role": "owner",
            "organization": { "id": "…", "name": "Verma Academy", "timezone": "Asia/Kolkata",
                              "public_form_key": "…" } }
}
```

**POST `/auth/login`** — public, 10/15 min.

```json
{ "email": "asha@example.com", "password": "…" }
```

`200` with the same shape as register. Failure is always `401 invalid_credentials`, whether the
email exists or not. Inactive user → `403 forbidden` with `"Account is disabled."`.

**POST `/auth/refresh`** — public endpoint, requires the token in the body.

```json
{ "refresh_token": "…" }
```

`200` `{ "access_token", "refresh_token", "token_type", "expires_in" }` — a new refresh token each
time. Presenting a revoked/rotated token → `401 token_reused` and the whole session family is
revoked. Expired → `401 token_expired`.

**POST `/auth/logout`** — auth required. Body optional `{ "refresh_token": "…" }`. Revokes the
session (all sessions when `all_devices: true`). `204`.

**GET `/auth/me`** — auth required.

```json
{
  "id": "…", "name": "Asha Verma", "email": "asha@example.com", "role": "owner",
  "organization": { "id": "…", "name": "Verma Academy", "display_name": "Verma Academy",
                    "timezone": "Asia/Kolkata", "notify_email": null,
                    "public_form_key": "…", "is_demo": false },
  "last_login_at": "2026-12-07T09:00:00Z"
}
```

**PATCH `/auth/me`** — auth required. `{ "name": "Asha V." }` → `200` user object. Email and
password are not changeable here.

**POST `/auth/password/forgot`** — public, 3/hour/email.

```json
{ "email": "asha@example.com" }
```

Always `202 { "message": "If that account exists, a reset link has been sent." }` — no account
enumeration. With no email provider configured, the link is printed to the backend console only
when `APP_ENV=development`, and the log line says so explicitly.

**POST `/auth/password/reset`** — public.

```json
{ "token": "…", "password": "…" }
```

`204`. Invalid, used or expired token → `422 validation_error` with
`details: [{ "field": "token", "issue": "This reset link is invalid or has expired." }]`.
On success all sessions for that user are revoked.

### 3.4 Organization

**GET `/organizations/me`** — auth required (owner only in v1). Returns the organization object
plus `public_form_url` (absolute, built from `FRONTEND_ORIGIN`).

**PATCH `/organizations/me`** — auth required.

```json
{ "name": "Verma Academy", "display_name": "Verma Academy", "timezone": "Asia/Kolkata",
  "notify_email": "owner@verma.example" }
```

`timezone` must be a valid IANA name (`422` otherwise). `is_demo` and `public_form_key` are not
writable. Changing the timezone affects future "today" calculations only.

### 3.5 Leads

**GET `/leads`** — auth required.

| Param | Type | Default | Notes |
|---|---|---|---|
| `q` | string (1–120) | — | Case-insensitive match on name, email, phone, course |
| `status` | csv of `LEAD_STATUS` | — | `status=new,contacted` |
| `priority` | csv of `LEAD_PRIORITY` | — | |
| `source` | csv of `LEAD_SOURCE` | — | |
| `owner_id` | uuid | — | |
| `has_follow_up` | bool | — | `true` = has a pending follow-up |
| `created_from`, `created_to` | date | — | Inclusive, org timezone |
| `sort` | `created_at`, `updated_at`, `name`, `priority`, `last_activity_at` + `:asc|:desc` | `created_at:desc` | |
| `page`, `page_size` | int | 1, 25 | max 100 |

Excludes `deleted_at IS NOT NULL`. Returns `Lead[]` with `next_follow_up_at`.

**POST `/leads`** — auth required.

```json
{
  "name": "Riya Sharma", "email": "riya@example.com", "phone": "+919876543210",
  "course_interest": "JEE Advanced", "preferred_contact_method": "whatsapp",
  "message": "Weekend batches?", "source": "phone", "priority": "high", "owner_id": null
}
```

Rules: `name` required, 1–120; at least one of `email`/`phone`; valid email format; phone
normalised to `+`/digits; `source` defaults `phone` for manual creation (`website_form` is reserved
for the public form); status always starts `new`.

`201` Lead. Side effects, all inside one transaction: activity `lead_created`, an automation run
per enabled `lead_created` automation, `last_activity_at` set.

`409 conflict` when the same email or phone already exists in a non-archived lead **and**
`?allow_duplicate=false` (default `false`). The error details include the existing lead id so the
UI can offer "Open existing lead" or "Create anyway" (`?allow_duplicate=true`).

**GET `/leads/{lead_id}`** — auth required. Returns the Lead plus:

```json
{
  "...lead fields": "...",
  "counts": { "notes": 4, "follow_ups_pending": 1, "follow_ups_completed": 3, "ai_suggestions": 2 },
  "recent_activity": [ "last 5 Activity objects" ]
}
```

Cross-workspace or soft-deleted → `404 not_found`.

**PATCH `/leads/{lead_id}`** — auth required.

Any subset of `{ name, email, phone, course_interest, preferred_contact_method, message, status, priority, owner_id }`.

Status changes are validated against the transition table in `DATABASE_SCHEMA.md §4`.
`409 invalid_transition` otherwise. `converted_at` is maintained automatically. Each changed field
writes an activity (`status_changed`, `priority_changed`, `owner_changed`, `lead_updated`).
A status change to `converted` fires `lead_status_changed` automations.

**DELETE `/leads/{lead_id}`** — auth required. Soft delete (`deleted_at = now()`), `204`.
Subsequent reads return `404`. Soft-deleted rows are purged after 30 days.

**POST `/leads/bulk`** — auth required.

```json
{ "ids": ["…", "…"], "action": "archive", "value": null }
```

`action` ∈ `archive | restore | set_status | set_priority | assign`. `value` carries the target
status/priority/uuid. Response:

```json
{ "updated": 12, "skipped": [{ "id": "…", "reason": "invalid_transition" }] }
```

Partial success is normal and reported per id; the endpoint never silently drops records.

### 3.6 Notes

**GET `/leads/{lead_id}/notes`** — auth required. Paginated, `sort=created_at:desc`.

**POST `/leads/{lead_id}/notes`** — auth required. `{ "body": "Called, asked for fee details." }`
(1–4000 chars). `201` note object. Writes activity `note_added` and bumps `last_activity_at`.

**PATCH `/notes/{note_id}`** — auth required. `{ "body": "…" }`. Author or owner only, else `403`.
Writes `note_updated`.

**PATCH `/leads/{lead_id}/notes/{note_id}`** — alias of the path above for the lead-detail URL
shape; identical behaviour.

**DELETE `/notes/{note_id}`** — auth required. `204`. Writes `note_deleted` (no body retained).

**DELETE `/leads/{lead_id}/notes/{note_id}`** — alias of the path above for the lead-detail URL
shape; identical behaviour.

### 3.7 Activity

**GET `/leads/{lead_id}/activity`** — auth required. Paginated, `sort=created_at:desc`,
optional `type` csv filter. Read-only; there is no create endpoint — activities are produced by
services only.

### 3.8 Follow-ups

**GET `/follow-ups`** — auth required.

| Param | Type | Default | Notes |
|---|---|---|---|
| `scope` | `today \| overdue \| upcoming \| completed \| all` | `all` | Buckets computed in org timezone |
| `lead_id` | uuid | — | |
| `assigned_to` | uuid | — | |
| `page`, `page_size` | int | 1, 25 | |
| `sort` | `due_at:asc\|desc` | `due_at:asc` | |

Bucket definitions:

| Scope | Predicate |
|---|---|
| `today` | `status='pending'` and `due_at` within today (org tz) |
| `overdue` | `status='pending'` and `due_at < start_of_today` |
| `upcoming` | `status='pending'` and `due_at >= start_of_tomorrow` |
| `completed` | `status='completed'` |
| `all` | any status |

Returns `{ "items": FollowUp[], "counts": { "today": 4, "overdue": 2, "upcoming": 9, "completed": 67 } }`.

**POST `/follow-ups`** — auth required.

```json
{ "lead_id": "…", "due_at": "2026-12-08T05:30:00Z", "notes": "Call about fees", "assigned_to": null }
```

Rules: lead must exist in the workspace and not be archived/deleted; `due_at` must be at least
`FOLLOW_UP_MIN_LEAD_MINUTES` (default 5) in the future; only one `pending` follow-up per lead
(`409 duplicate_pending_follow_up` — the UI should offer reschedule). `assigned_to` defaults to the
authenticated user when omitted; an explicit `null` leaves it unassigned. Assignees must be active
users in the same workspace. Also bumps the lead's `last_activity_at` and writes
`follow_up_scheduled`.

**GET `/follow-ups/{follow_up_id}`** — auth required. One follow-up, scoped to the workspace.

**PATCH `/follow-ups/{follow_up_id}`** — auth required. `{ "due_at"?, "notes"?, "assigned_to"? }`.
Reschedule writes `follow_up_rescheduled`; the reminder idempotency key changes with `due_at`, so
the new due date gets its own reminder.

**POST `/follow-ups/{follow_up_id}/complete`** — auth required. `204`. Sets `completed_at`, updates
lead `last_contacted_at` and `last_activity_at`, writes `follow_up_completed`. Any queued/failed
reminder run for that follow-up is marked `skipped` with reason `completed`. Completing twice →
`409 invalid_transition`.

**POST `/follow-ups/{follow_up_id}/cancel`** — auth required. `204`. Writes `follow_up_cancelled`;
pending reminders become `skipped` with reason `cancelled`.
**POST `/follow-ups/{follow_up_id}/reopen`** — auth required. `204`. `completed → pending`, clears
`completed_at`, keeps `due_at` unless supplied. A supplied date must satisfy the same future
minimum; an existing pending follow-up for the lead → `409 duplicate_pending_follow_up`.

### 3.9 Automations

**GET `/automations`** — auth required. Returns the five workflow rows (auto-provisioned at
workspace creation, never deletable), each with `last_run` and `runs_last_24h`.

**GET `/automations/email-status`** — auth required. Reports whether the configured email provider
can transmit messages; it exposes no credentials.

```json
{ "enabled": false, "provider": "recorded_only" }
```

`enabled` is `true` only when a real provider is configured; otherwise delivery is recorded but not
transmitted. The Automation Center uses this to label the delivery banner honestly.

**GET `/automations/{automation_id}`** — auth required. One workflow with the same shape, scoped to
the workspace.

| `key` | `trigger` | `action_type` |
|---|---|---|
| `new_lead_acknowledgement` | `lead_created` | `send_email` |
| `owner_new_lead_alert` | `lead_created` | `send_email` |
| `follow_up_reminder` | `follow_up_due` | `send_email` |
| `inactive_lead_detection` | `lead_inactive` | `create_follow_up` |
| `status_change_notification` | `lead_status_changed` | `send_email` |

**PATCH `/automations/{automation_id}`** — auth required.

```json
{ "is_enabled": false, "config": { "subject_template": "…", "body_template": "…" } }
```

`config` is validated against the per-key contract in `DATABASE_SCHEMA.md §3.9`; template variables
outside the allow-list → `422 validation_error` naming the variable. `trigger`, `action_type` and
`key` are immutable. `action_type` is `send_email` for the four email workflows and
`create_follow_up` for `inactive_lead_detection`, which schedules a follow-up instead of sending
mail. `status_change_notification` also accepts `config.notify_on`, a list of lead statuses that
should trigger it.

Runs are produced by business events (lead created, status changed) and by the background engine
(follow-up due, inactive lead). The engine is an in-process asyncio task controlled by
`SCHEDULER_ENABLED`, `SCHEDULER_POLL_SECONDS`, `SCHEDULER_BATCH_SIZE` and
`SCHEDULER_STALE_AFTER_MINUTES`; the token-authenticated `/internal/scheduler/tick` endpoint can
also run one tick from an external free-tier cron. Transient delivery failures
retry after 1, 5 and 25 minutes up to `AUTOMATION_MAX_ATTEMPTS`; non-transient failures stay
terminal. The same event cannot enqueue a duplicate run because idempotency keys are derived
server-side.

**GET `/automation-runs`** — auth required. Params: `automation_id`, `status` (csv of `RUN_STATUS`),
`lead_id`, `from`, `to`, `sort=created_at:desc`, paginated.
**GET `/automations/{automation_id}/runs`** — same shape, scoped.

**GET `/notifications`** — auth required. Params: `status`, `lead_id`, `from`, `to`, paginated,
`sort=created_at:desc`. Used by the Automation Center delivery log.

### 3.10 Dashboard

**GET `/dashboard/summary`** — auth required. Optional `days` ∈ `7 | 30 | 90` (default `7`).
The query accepts any integer `1..366`; a well-formed value outside `7 | 30 | 90` returns
`400 bad_request` (`days must be one of 7, 30 or 90.`), and a value outside `1..366` is a `422`
validation error. The same rule applies to `/dashboard/trends` and `/dashboard/sources`.

```json
{
  "total_leads": 248,
  "new_leads": 42,
  "follow_ups_due": 18,
  "follow_ups_overdue": 4,
  "converted_leads": 67,
  "conversion_rate": 27.0,
  "period": { "from": "2026-12-01", "to": "2026-12-07", "days": 7, "timezone": "Asia/Kolkata" }
}
```

**GET `/dashboard/trends`** — auth required. `days` follows the summary rule. Returns
`{ "points": [{ "date": "2026-12-01", "created": 12, "converted": 4 }] }`, zero-filled for days
with no data. `converted` here is the **creation-cohort** number (leads created that day that are
converted today), so the line can never exceed `created`.

**GET `/dashboard/sources`** — auth required. `days`. Returns
`{ "items": [{ "source": "website_form", "count": 120, "percent": 48.4 }] }` over leads created in
the period.

**GET `/dashboard/upcoming-follow-ups`** — auth required. `limit` (default 5, max 20). Pending,
ordered by `due_at`, returns FollowUp[].

**GET `/dashboard/recent-activity`** — auth required. `limit` (default 10, max 50). Activity[],
workspace-wide.

### 3.11 Analytics

All analytics accept `from` and `to` dates (default: last 30 days inclusive) and use the
organization timezone. Definitions are normative; the frontend renders exactly these values.

**GET `/analytics/overview`**

```json
{
  "period": { "from": "2026-11-08", "to": "2026-12-07", "timezone": "Asia/Kolkata" },
  "total_leads": 248,
  "enquiries_in_period": 96,
  "converted_in_period": 21,
  "conversion_rate_all_time": 27.0,
  "cohort_conversion_rate": 21.9,
  "follow_up_completion_rate": 84.2,
  "avg_time_to_first_follow_up_hours": null
}
```

**GET `/analytics/timeseries`** — params `from`, `to`, `interval` ∈ `day | week | month`
(default `day`, max 366 buckets).

```json
{ "interval": "week",
  "points": [{ "bucket_start": "2026-11-03", "created": 24, "converted": 6 }] }
```

**GET `/analytics/breakdown`** — params `from`, `to`, `dimension` ∈ `status | source | course`.

```json
{ "dimension": "status",
  "items": [{ "key": "new", "label": "New", "count": 42, "percent": 16.9 }] }
```

**GET `/analytics/follow-ups`** — params `from`, `to`.

```json
{ "completed": 67, "cancelled": 8, "overdue_open": 5, "pending_open": 18,
  "completion_rate": 84.2, "points": [{ "bucket_start": "2026-11-03", "completed": 14, "overdue": 2 }] }
```

**Normative metric definitions**

| Metric | Definition |
|---|---|
| `total_leads` | `COUNT(leads)` where `deleted_at IS NULL AND status <> 'archived'` |
| `new_leads` | `COUNT(leads)` created in `[from, to]`, `deleted_at IS NULL` (archived leads still count as enquiries received) |
| `follow_ups_due` | `COUNT(follow_ups)` where `status='pending' AND due_at <= end_of_today(org_tz)` — includes overdue |
| `follow_ups_overdue` | subset where `due_at < start_of_today(org_tz)` |
| `converted_leads` | `COUNT(leads)` where `status='converted' AND deleted_at IS NULL` |
| `conversion_rate` | `converted_leads / total_leads * 100`, one decimal; `0.0` when `total_leads = 0` |
| `enquiries_in_period` | leads created in `[from, to]` |
| `converted_in_period` | leads with `converted_at` in `[from, to]` and `deleted_at IS NULL` |
| `cohort_conversion_rate` | leads **created** in `[from, to]` that are `converted` now, ÷ `enquiries_in_period` — always ≤ 100% |
| `follow_up_completion_rate` | `completed / (completed + cancelled + overdue_open)` for follow-ups with `due_at` in `[from, to]` |
| `source_distribution` | group by `source` over leads created in range; `percent` of that set |
| `status_distribution` | point-in-time counts of current `status` for non-deleted leads, `archived` included as its own bucket |
| `course_interest_distribution` | group by trimmed `course_interest`, `"Unspecified"` for null/blank, top 8 then `"Other"` |
| `avg_time_to_first_follow_up_hours` | mean of `first_follow_up.created_at - lead.created_at` for leads in range that have a follow-up; `null` when no data |

Percentage denominators are always stated on screen (tooltip/subtext), never implied.

### 3.12 AI

All AI endpoints require authentication and are scoped to the caller's organization. A lead or
suggestion in another workspace returns `404`, never `403`.

**GET `/ai/status`** — reports what this build can actually do.

```json
{ "enabled": true, "provider": "gemini", "model": "gemini-2.5-flash",
  "reason": "AI generation is enabled. Every suggestion still needs a human to review it; nothing is sent or changed automatically.",
  "features": ["summary", "insights", "reply_draft", "next_step"] }
```

Enabled requires `AI_ENABLED=true`, `AI_PROVIDER=gemini` and a non-empty `GEMINI_API_KEY`. Otherwise
the response is the honest unavailable state, for example:

```json
{ "enabled": false, "provider": null, "model": null,
  "reason": "AI is enabled but GEMINI_API_KEY is not configured. Generation is unavailable.",
  "features": ["summary", "insights", "reply_draft", "next_step"] }
```

The model is only reported when generation is actually available. The API key never appears in any
response or log.

**POST `/ai/leads/{lead_id}/summary`** — factual lead summary.
**POST `/ai/leads/{lead_id}/insights`** — observations, risks and focus.
**POST `/ai/leads/{lead_id}/next-step`** — one recommended next action with rationale and urgency.
**POST `/ai/leads/{lead_id}/reply-draft`** — optional body `{ "tone": "professional" }`; accepts
`professional`, `friendly` or `concise`.

Each endpoint consumes the additive per-user (10/hour), per-workspace (30/24 h) and global
(100/24 h) buckets atomically and returns one stored `AISuggestion`:

| Kind | `content` shape |
|---|---|
| `summary` | `{summary, key_points[], next_step}` |
| `insights` | `{headline, observations[], risks[], recommended_focus}` |
| `next_step` | `{next_step, rationale, urgency}` (`low`/`medium`/`high`) |
| `reply_draft` | `{subject, body, tone}` |

Generation rules:

- Only stored fields for that lead are sent: name, contact details, course, message, source,
  status, priority, owner name, enquiry count, timestamps, and the most recent six notes, eight
  activities and five pending follow-ups. Free text is length-trimmed.
- The lead record is serialised as JSON and wrapped in `<lead_record>`; `<` is escaped so user text
  cannot close the wrapper. The system instruction marks the record as untrusted data and forbids
  inventing names, contact details, prices, dates or commitments.
- The response must be a single JSON object matching the kind's schema with no extra keys. Output
  containing an email address or phone number that is not the lead's stored value is rejected.
- An identical request for unchanged lead data reuses the latest `ready` suggestion for 24 hours
  and returns `cached: true`; the provider is not called again.
- A `200` is always a stored suggestion, never a lead change. No email, SMS, status, owner or
  follow-up is changed by generation.

Error mapping:

| Condition | Response |
|---|---|
| Disabled, missing key, unsupported provider, key rejected by provider, model missing | `503 ai_unavailable` |
| Provider quota/rate limit | `429 ai_quota_exceeded` with `Retry-After` when supplied |
| Provider timeout | `504 ai_timeout` |
| Provider 5xx or network failure | `503 ai_provider_error` |
| Invalid/empty/over-long JSON, wrong structure, extra keys, safety refusal, invented contact details | `502 ai_invalid_response` |

For `502 ai_invalid_response` a row with `status='failed'` and `error_code` is stored for audit; it
is never shown as a usable suggestion. Transport, quota, timeout and credential failures write no
row. No generated text is rendered as HTML.

**GET `/ai/suggestions`** — auth required. Optional `lead_id`, `kind`, `page`, `page_size`.
Returns `Page[AISuggestion]` newest first. `kind` accepts the four generated kinds plus the legacy
stored-only `categorization` and `priority`.

**GET `/ai/leads/{lead_id}/suggestions`** — auth required; the same page scoped to one lead.

Stored suggestions remain readable with no provider configured. Rows generated before a provider
was removed keep their recorded `provider`/`model`; nothing is regenerated.

**POST `/ai/suggestions/{suggestion_id}/apply`**

- `categorization` (legacy) → sets `course_interest` (when non-empty) and `priority`; `409` if
  already decided.
- `priority` (legacy) → sets `priority`.
- `summary`, `insights`, `next_step`, `reply_draft` → `409 automation_not_applicable`. These four
  are reference-only: copy or dismiss them, nothing is written to the lead or sent to anyone.

Response: `{ "suggestion": AISuggestion, "lead": Lead | null }`. Applying a legacy suggestion writes
an `ai_suggestion_applied` activity with the suggestion id and changed fields.

**POST `/ai/suggestions/{suggestion_id}/dismiss`** — `204`, status → `dismissed`. Works for every
ready suggestion, including reply drafts.

### 3.13 Public enquiry form

No authentication. The `form_key` is a 32-byte URL-safe token in `organizations.public_form_key`.

**GET `/public/forms/{form_key}`** — `200`:

```json
{ "organization": { "display_name": "Verma Academy" },
  "course_suggestions": ["JEE", "NEET", "IELTS", "Foundation", "General enquiry"],
  "intro": "Tell us what you are preparing for and we will call you back." }
```

No contact details, internal ids or counts are exposed. Unknown key → `404 not_found`.

**POST `/public/forms/{form_key}/enquiries`**

```json
{ "name": "Riya Sharma", "email": "riya@example.com", "phone": "+919876543210",
  "course_interest": "JEE", "preferred_contact_method": "whatsapp",
  "message": "Weekend batches?", "honeypot": "" }
```

`201`:

```json
{ "reference": "LF-7QK2M4", "received_at": "2026-12-07T09:15:00Z", "duplicate": false }
```

- `honeypot` must be empty; a filled value returns `201` with a fake reference and creates nothing
  (bots get no signal).
- At least one of email/phone required; `message` ≤ 2000 chars.
- Duplicate detection: an existing non-deleted lead in the workspace with the same normalised
  email **or** phone within the last 90 days → increments its `enquiry_count`, appends a
  `duplicate_enquiry` activity with the new message, returns `duplicate: true`. No second lead row
  and no second notification is queued.
- The response never contains a lead id or any stored data, so the public endpoint cannot be used to
  read records.
- Rate limits from §1.7 apply before validation work is done. The IP and identifier buckets are
  consumed atomically.
- A duplicate within the 90-day window increments `enquiry_count`, appends a `duplicate_enquiry`
  activity containing the new message/course interest, and leaves the stored lead fields unchanged:
  an unauthenticated caller can never overwrite existing lead data.
- Queues `lead_created` automation runs for genuinely new leads. Delivery follows the configured
  provider; with no provider it is recorded as `logged` (`provider='recorded_only'`) and no email is
  transmitted.

### 3.14 Demo

**POST `/demo/reset`** — auth required, owner of a demo organization.

`200 { "leads": 2, "follow_ups": 1, "activities": 6, "reset_at": "..." }`.

The counts are what was **deleted**, not reseeded. The operation runs in one transaction and
removes leads (with cascading notes and follow-ups), activity, automation runs and notifications
for that workspace. The organization, its users, automation configuration and profile are kept.
Seeding sample records is not implemented; this endpoint never fabricates a restore.
`403 forbidden` for any non-demo workspace.

### 3.15 Internal scheduler trigger

**POST `/internal/scheduler/tick`** — requires the `X-Scheduler-Token` header (not a user bearer
token). Returns `404 not_found` when `SCHEDULER_TRIGGER_TOKEN` is blank and `401 unauthorized` when
the header is missing or wrong (constant-time comparison). With a matching token it runs one
scheduler tick — stale-run recovery, due follow-up/inactivity enqueueing, rate-limit pruning and
bounded execution — and returns the counters:

```json
{
  "recovered": 0,
  "enqueued_follow_ups": 0,
  "enqueued_inactive_leads": 0,
  "pruned_rate_limit_events": 0,
  "execution": {
    "selected": 2,
    "succeeded": 2,
    "failed": 0,
    "skipped": 0,
    "already_claimed": 0,
    "not_found": 0
  }
}
```

Every job is still scoped by `organization_id` inside the engine, and repeated or concurrent
triggers are idempotent because runs are uniquely keyed and claimed with a conditional `UPDATE`.
Production requires a random token of at least 32 characters. The prepared GitHub Actions workflow
is the free-tier external caller; it is best effort, not a delivery guarantee.

---

## 4. Endpoint → frontend coverage

| Phase 3 page | Endpoints used |
|---|---|
| A. Landing | none (static); sign-in and register links, plus the public form route `/enquiry/{form_key}` opened from Settings |
| B. Auth | `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/me`, `/auth/password/forgot`, `/auth/password/reset` |
| C. Dashboard | `/dashboard/summary`, `/dashboard/trends`, `/dashboard/sources`, `/dashboard/upcoming-follow-ups`, `/dashboard/recent-activity` |
| D. Lead management | `/leads` (all params), `/leads/bulk`, `/leads/{id}`, `/meta/enums`, `/meta/owners` |
| E. Lead details | `/leads/{id}`, `/leads/{id}/notes`, `/notes/{id}`, `/leads/{id}/activity`, `/follow-ups?lead_id={id}`, `/follow-ups`, `/meta/owners` |
| F. Public enquiry form | `/public/forms/{key}`, `/public/forms/{key}/enquiries` |
| G. Automation center | `/automations`, `/automations/email-status`, `/automations/{id}`, `/automation-runs`, `/notifications`, `/ai/status` (banner) |
| H. Follow-up center | `/follow-ups` (scopes), `/follow-ups/{id}`, `/follow-ups/{id}/complete`, `/cancel`, `/reopen` |
| I. AI assistant | `/ai/status`, `/ai/suggestions`, `/ai/leads/{id}/suggestions`, `/ai/leads/{id}/summary`, `/ai/leads/{id}/insights`, `/ai/leads/{id}/reply-draft`, `/ai/leads/{id}/next-step`, `/ai/suggestions/{id}/apply`, `/ai/suggestions/{id}/dismiss` |
| J. Analytics | `/analytics/overview`, `/analytics/timeseries`, `/analytics/breakdown`, `/analytics/follow-ups` |
| Settings | `/auth/me`, `/organizations/me`, `/demo/reset` (demo only), `/health` |
| Infrastructure | `/health`, `/health/ready`, `/meta/enums` (bootstrap), `/auth/me` (bootstrap), `/internal/scheduler/tick` (external cron, token-authenticated) |

Every endpoint above belongs to at least one page or to infrastructure. There are no orphan
endpoints, and no page requires an endpoint missing from this table. Phase 7 verified this matrix
against the running backend; the paths and shapes below are what the shipped client calls.

---

## 5. Contract testing strategy

| Layer | Test | Phase |
|---|---|---|
| Schema ↔ API | Response models serialise every documented field; snapshot a lead payload | 5 |
| Auth | Register → login → refresh → reuse detection → logout | 5 |
| Isolation | Cross-workspace GET/PATCH/DELETE for every resource returns 404 | 5 |
| Validation | One test per documented 422 rule; enum violations return 422 | 5, 9 |
| Rate limits | Exceed each bucket, assert 429 + `Retry-After` | 6, 9 |
| Idempotency | Replay `Idempotency-Key`, assert single row and `Idempotent-Replay` | 5 |
| Public form | Honeypot, duplicate merge, limit, no data leakage in response | 7, 9 |
| Automation | Trigger fires once, retries capped at 3, `logged` when no provider | 6 |
| AI | Unavailable, cached, invalid output rejected, apply requires human action | 8 |
| Analytics | Seeded fixture with known counts asserts every formula in §3.11 | 7, 9 |
| OpenAPI | Generated schema contains every path and method in this document | 9 |

---

## 6. Versioning policy

`/api/v1` is frozen once Phase 7 completes. Additive changes (new optional fields, new endpoints)
are non-breaking and do not bump the version. Removing or renaming a field, or changing a status
string, requires `/api/v2` plus a migration note in `PROJECT_PROGRESS.md`. The frontend pins `v1`
in one place: `src/services/real.ts` (`BASE_URL` + `API_PREFIX`).
