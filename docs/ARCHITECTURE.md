# Architecture — LeadFlow AI

**Status:** Living document; current through Phase 8
**Version:** 1.0
**Last updated:** 2026-12-14
**Companion documents:** `DATABASE_SCHEMA.md`, `API_SPECIFICATION.md`, `IMPLEMENTATION_PLAN.md`

---

## 1. Purpose and scope

LeadFlow AI is a lead management and automation product for coaching institutes and other
enquiry-driven businesses. It captures enquiries, organises them into a pipeline, schedules
follow-ups, runs configurable automations, reports on performance, and optionally uses AI to
summarise and categorise enquiries.

This document defines **how the system is put together and why**. It is the reference that the
schema, API contract and implementation plan must agree with. Where a rule here conflicts with
another document, this document wins and the other is corrected.

**Scope of v1:** single-workspace-per-user SaaS, one PostgreSQL-compatible schema, one backend
process plus a scheduler loop, React SPA. No microservices, no message broker, no Kubernetes.

---

## 2. Constraints that shaped the design

| Constraint | Consequence |
|---|---|
| Windows 11, 16 GB RAM, no GPU | No Docker requirement, no local LLM, SQLite first |
| Zero budget | SQLite, local dev server, free-tier hosting, optional free Gemini tier |
| One developer learning | Fewer moving parts; explicit, boring technology |
| Portfolio-grade quality | Real state transitions, real tests, honest failure states |
| SQLite now, PostgreSQL later | Portable column types, no PG-only features, Alembic migrations |
| 60-minute access tokens, no paid infra | Stateless access tokens + DB-backed refresh sessions |

### Explicit non-goals for v1

- Multi-user workspaces / invitations / role management beyond a single owner
- File attachments, CSV import, email inbox sync, SMS sending
- Real-time updates (WebSockets), mobile apps, offline mode
- Billing, subscriptions, feature gating by plan
- Multi-region, horizontal scaling, queue workers

Each is a deliberate exclusion, not an oversight. Adding them later must not require a schema
rewrite, which is why workspace and role columns exist from day one.

---

## 3. System context

```mermaid
flowchart LR
    subgraph Client
        B[Browser<br/>React SPA]
    end

    subgraph Server["Single backend process"]
        API[FastAPI<br/>REST /api/v1]
        SCH[Scheduler loop<br/>60 s tick]
        ENG[Automation engine]
        AIC[AI client]
    end

    DB[(SQLAlchemy<br/>SQLite dev / PostgreSQL prod)]
    MAIL[Email provider<br/>SMTP / API]
    GEM[Gemini API<br/>optional]
    CRON[External cron<br/>free-tier trigger]

    B -->|HTTPS JSON + Bearer| API
    CRON -->|POST scheduler/tick<br/>X-Scheduler-Token| API
    API --> DB
    SCH --> ENG
    ENG --> DB
    ENG -->|only if configured| MAIL
    AIC -->|only if key present| GEM
    API --> AIC
```

Three runtime components, one deployable unit:

1. **HTTP API** — synchronous request/response, all business rules.
2. **Scheduler** — a single `asyncio` task started in the FastAPI lifespan that ticks every 60
   seconds and asks the engine what is due.
3. **Automation engine** — pure functions plus a DB transaction; invoked by API events (lead
   created, status changed) and by the scheduler (follow-up due, inactive lead).

There is no Celery, Redis or RabbitMQ. Rationale: no extra service to install on Windows, no second
process to supervise, and the workload (tens of leads per day) fits comfortably in one process.
For the ₹0 hosted deployment (Cloudflare Pages + Render Free + Neon Free), an optional external
free-tier cron (prepared GitHub Actions workflow) can call the token-authenticated
`POST /api/v1/internal/scheduler/tick` to wake a sleeping Render service and run the same
idempotent tick. This is best effort, not a scheduling guarantee. The trade-offs are documented
in section 14 and `docs/DEPLOYMENT.md`.
---

## 4. Layered structure

```
backend/app/
  main.py            app factory, lifespan (scheduler start/stop), router mounting
  core/              config, security, errors, logging, rate limiting, clock
  database/          engine, session factory, base model, migrations (Alembic)
  models/            SQLAlchemy ORM models — one module per aggregate
  schemas/           Pydantic contracts: request, response, internal
  api/               routers only: parse, authorise, delegate, serialise
  services/          business logic: leads, follow-ups, analytics, auth, dashboard
  automation/        registry, trigger handlers, executor, scheduler
  ai/                provider protocol, Gemini adapter, prompt builders, validators
```

**Dependency rule:** `api → services → models/database`. `automation` and `ai` may use
`services`; `services` never import `api` or FastAPI request objects. This keeps business logic
testable without an HTTP client and prevents circular imports as the codebase grows.

**Why routers stay thin:** a route handler that both parses input and implements business rules
cannot be reused by the scheduler. Every rule the scheduler needs lives in `services/`.

---

## 5. Domain model at a glance

Full column-level detail is in `DATABASE_SCHEMA.md`.

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ USERS : "has"
    ORGANIZATIONS ||--o{ LEADS : "owns"
    ORGANIZATIONS ||--o{ AUTOMATIONS : "configures"
    USERS ||--o{ SESSIONS : "authenticates"
    USERS ||--o{ LEADS : "assigned to"
    LEADS ||--o{ LEAD_NOTES : "has"
    LEADS ||--o{ FOLLOW_UPS : "has"
    LEADS ||--o{ ACTIVITIES : "records"
    LEADS ||--o{ AI_SUGGESTIONS : "generates"
    LEADS ||--o{ NOTIFICATIONS : "receives"
    AUTOMATIONS ||--o{ AUTOMATION_RUNS : "executes"
    AUTOMATION_RUNS ||--o{ NOTIFICATIONS : "produces"
```

Aggregates:

| Aggregate | Table(s) | Responsibility | Mutability |
|---|---|---|---|
| Organization | `organizations` | Workspace boundary, timezone, public form key, demo flag | Rarely |
| User | `users` | Identity, credentials, workspace membership | Rarely |
| Session | `sessions`, `password_reset_tokens` | Refresh-token state and single-use reset tokens | Append + revoke |
| Lead | `leads` | Pipeline state, contact data, ownership | Frequently |
| Note | `lead_notes` | Human notes attached to a lead | Frequently |
| Follow-up | `follow_ups` | A committed future action tied to a lead | Frequently |
| Activity | `activities` | Immutable audit trail per lead | Append-only |
| Automation + Run | `automations`, `automation_runs` | Configuration and execution history | Config rarely, runs append-only |
| Notification | `notifications` | What was actually sent, to whom, with what result | Append-only after terminal state |
| AI suggestion | `ai_suggestions` | Generated content awaiting human decision | Status changes only |
| Throttle | `rate_limit_events` | Sliding-window request counters | Append + prune |

**Why an activity table instead of deriving history from columns:** a lead's timeline is a
product feature (Phase 3F), an audit requirement (Phase 5), and the source of "last activity"
used by inactive-lead detection. Deriving it from mutable rows would lose the sequence.

---

## 6. Tenancy and data isolation

```mermaid
flowchart TD
    R[Request] --> T[Decode access token]
    T --> C["claims: sub, org, role"]
    C --> D["Repository call with organization_id"]
    D --> Q["SELECT ... WHERE organization_id = :org"]
    Q --> R2[Row or 404]
```

Rules:

1. `organization_id` is present on **every** tenant-owned table, including child tables, even
   when it is reachable through a parent. This allows a single `WHERE organization_id = :org`
   predicate on every query and makes omission a visible mistake.
2. `organization_id` is taken **only** from the verified token claim. It is never accepted in a
   request body or query string.
3. Requests for another workspace's resource return **404**, not 403. Returning 403 confirms the
   record exists, which is an enumeration leak.
4. Every list endpoint applies the tenant predicate before any filter or search clause.
5. A regression test issues cross-workspace reads, updates and deletes for each resource and
   asserts 404. This test is part of Phase 5 acceptance, and re-run in Phase 9.

**Why one workspace per user in v1:** registration auto-creates an organization and makes the
user its `owner`. Real isolation is therefore per user today, while `organization_id` and `role`
give a migration path to teams without touching lead rows.

### Demo isolation

The demo workspace is an ordinary organization with `is_demo = true`, owned by a separate demo
user. Its purpose is to hold seeded fictional records; the seed command itself lands in Phase 10, so
no demo organization exists yet. Consequences:

- Demo data is isolated by the same tenant predicate as real data — not by a flag in queries.
- `POST /api/v1/demo/reset` refuses (403) unless the caller's organization has `is_demo = true`.
- Real accounts can never see demo records, and the demo account cannot touch real records.
- The public demo enquiry form uses the demo organization's `public_form_key`, so submissions
  land in the demo workspace only.

---

## 7. Authentication and session architecture

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as API
    participant S as sessions table

    U->>A: POST /auth/login {email, password}
    A->>A: verify argon2id hash (constant-time)
    A->>S: insert session (refresh hash, family, expiry)
    A-->>U: access token (60 min) + refresh token (7 d)
    U->>A: GET /leads  Authorization: Bearer <access>
    A->>A: verify signature, exp, type=access
    U->>A: POST /auth/refresh {refresh_token}
    A->>S: lookup hash, check expiry/revocation
    A->>S: revoke old, insert successor (same family)
    A-->>U: new access + new refresh
```

| Decision | Choice | Why |
|---|---|---|
| Password hash | argon2id (`argon2-cffi`), 64 MiB, t=3 | Memory-hard; no bcrypt 72-byte truncation; maintained library |
| Access token | JWT HS256, 60 min, claims `sub`, `org`, `role`, `jti`, `type` | Stateless verification on every request |
| Refresh token | 32 random bytes, returned once, stored as SHA-256 hash | A DB leak cannot be replayed |
| Refresh lifetime | 7 days, rotating on use | Limits stolen-token value |
| Reuse detection | Presenting a revoked token revokes its whole `family_id` | Detects theft, forces re-login |
| Transport | `Authorization: Bearer`, tokens in memory + `localStorage` | No cookies means no CSRF surface; XSS is mitigated by React escaping and CSP |
| Logout | Revoke session row | Refresh token dies immediately |
| Role model | `owner` only | Multi-role is a future feature; the column exists so it is not a migration |

**Deliberate limitation:** access tokens cannot be revoked before expiry; that is the cost of
statelessness. A 60-minute window is an accepted trade-off at this scale.

**Password reset:** a single-use token (SHA-256 hashed, 30-minute expiry) is emailed. When no
email provider is configured, the link is written to the backend console **only** when
`APP_ENV=development`; in any other environment the endpoint returns the same generic 202
response and the operator is warned in the log. This is stated plainly rather than pretending
delivery works.

**Not in v1:** email verification, MFA, social login, organisation invitations. Known limitation,
recorded in `PROJECT_PROGRESS.md`.

---

## 8. API conventions

Full endpoint contracts are in `API_SPECIFICATION.md`. Shared rules:

- Base path `/api/v1`; all responses `application/json; charset=utf-8`.
- JSON keys are **snake_case** everywhere. One convention from database to Pydantic to
  TypeScript means no mapping layer and no rename bugs. TypeScript uses `snake_case` properties.
- Timestamps are ISO-8601 UTC with `Z`; the server never emits local-time strings. Display
  conversion happens in the browser using the organization timezone.
- IDs are UUIDv4 strings.
- Errors always use one envelope:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request body is invalid.",
    "details": [{ "field": "email", "issue": "Enter a valid email address." }],
    "request_id": "0f6c1e2a-..."
  }
}
```

- Validation failures are 422, auth failures 401, permission/workspace failures 403, missing
  resources 404, state conflicts 409, rate limits 429.
- Lists return `{ "items": [...], "page": 1, "page_size": 25, "total": 128, "total_pages": 6 }`.
- Sorting is whitelisted per endpoint (`sort=created_at:desc`); unknown fields are 422.

**Why one error envelope:** the frontend has exactly one error-rendering path, and the
`request_id` appears in logs, so a user-visible failure can be traced to a server line.

---

## 9. Automation architecture

### 9.1 Model

```mermaid
stateDiagram-v2
    [*] --> queued: trigger matched
    queued --> running: executor claims run
    running --> succeeded: action committed
    running --> failed: provider/action error
    running --> skipped: guard failed (disabled, opt-out, duplicate)
    failed --> queued: retry (attempt < 3)
    queued --> skipped: attempt limit reached
    succeeded --> [*]
    failed --> [*]
    skipped --> [*]
```

An automation row is `trigger + single action + JSON config`. Multi-step workflows are expressed
as several automations sharing a trigger (for example "acknowledge the lead" and "alert the
owner" both listen to `lead_created`). This keeps each run small, independently retryable and
independently observable, and avoids a workflow DSL nobody asked for.

### 9.2 Triggers and their source

| Trigger | Fired by | Payload |
|---|---|---|
| `lead_created` | API, inside the creating transaction's after-commit hook | `lead_id` |
| `lead_status_changed` | API, after a status transition is committed | `lead_id`, `from_status`, `to_status` |
| `follow_up_due` | Scheduler tick, for pending follow-ups past `due_at` | `follow_up_id`, `lead_id` |
| `lead_inactive` | Scheduler tick, once per lead per inactivity window | `lead_id`, `days_inactive` |

### 9.3 Execution pipeline

1. **Match** — load enabled automations for the organization and trigger.
2. **Guard** — check preconditions: lead not deleted, lead not archived (unless the rule is
   about archiving), automation enabled, email grace rules satisfied.
3. **Idempotency** — compute a deterministic key and attempt insert into `automation_runs`.
   A duplicate-key violation means the work is already done or queued: exit silently with
   `skipped`. This is the single mechanism preventing double emails.
4. **Action** — render the template from stored fields only, then deliver via the configured
   provider (or record `logged` when none exists), and write the notification row.
5. **Commit** — run status, notification status, activity entry and lead `last_activity_at`
   update in one transaction, so the log can never claim a send that was rolled back.

Idempotency keys:

| Trigger | Key material |
|---|---|
| `lead_created` | `automation.key + lead_id + "created"` |
| `lead_status_changed` | `automation.key + lead_id + to_status + transition_id` |
| `follow_up_due` | `automation.key + follow_up_id + due_at` |
| `lead_inactive` | `automation.key + lead_id + inactivity_bucket_date` |

### 9.4 Retry and failure policy

- Retry only transient failures (provider timeout, 5xx, connection reset). Validation errors and
  suppression are terminal.
- Maximum 3 attempts with exponential backoff (1 min, 5 min, 25 min), recorded in
  `automation_runs.attempt_count`; the scheduler owns the retry clock.
- A failed run is visible in the Automation Center with its error code and message. Failures are
  never swallowed.
- **Email is not claimed to work until a provider is configured and verified.** Without a
  provider, notifications are recorded as `logged` and the UI labels them "Recorded only — email
  provider not configured."

### 9.5 Scheduling model

Every 60 seconds the scheduler:

1. Finds pending follow-ups with `due_at <= now` that have no `follow_up_due` run yet.
2. Finds active leads (`new`, `contacted`, `qualified`) whose `last_activity_at` is older than the
   organizational inactivity window and that have no open future follow-up.
3. Enqueues runs, then executes up to a bounded batch (default 25) sequentially.

Guarantees: at-most-once delivery per (automation, event) via the idempotency key; eventual
execution within one tick plus batch time; bounded work per tick so a backlog cannot stall the
HTTP event loop. The blocking DB work is executed with `run_in_threadpool`.

**Free-tier hosted behaviour:** the in-process loop still runs every 60 s while the Render Free
service is awake. Render sleeps after 15 minutes without inbound traffic; in-process ticks pause
while asleep. The prepared GitHub Actions cron (best effort, minimum 5 minutes, can be delayed)
POSTs to `/api/v1/internal/scheduler/tick` with `X-Scheduler-Token`, which wakes the service and
runs the identical tick (recovery, enqueueing, rate-limit pruning and bounded execution). The
route returns 404 when unconfigured, 401 on missing/wrong token, uses constant-time comparison,
and is safe to repeat because run claims are conditional and idempotency keys are unique. Timing
is therefore near-real-time, not guaranteed on ₹0; a paid always-on worker would be required for
guaranteed timeliness.

**Known limitation:** the scheduler runs inside the API process. With multiple workers each
process would tick, so production runs a single worker (see section 14).

---

## 10. AI integration boundaries

```mermaid
flowchart LR
    U[User clicks Generate] --> P[POST /ai/leads/:id/summary]
    P --> G[Guard: key configured? rate limit? lead visible?]
    G --> C{Cache hit by input_hash?}
    C -->|yes| R[Return stored suggestion]
    C -->|no| PR[Prompt builder<br/>only stored lead fields]
    PR --> V[Gemini API<br/>bounded timeout, no automatic retry]
    V --> VAL[Pydantic validation<br/>strict schema]
    VAL -->|invalid| E[502 ai_invalid_response]
    VAL -->|valid| S[Persist ai_suggestions row]
    S --> R2[Return as suggestion, not fact]
```

Hard rules:

1. The API key exists only in backend environment variables. It is never sent to the browser, and
   never embedded in a build artifact.
2. AI is never on a request path that must succeed. If unconfigured, the endpoint returns
   `503 ai_unavailable` and the UI shows an explanatory empty state. Core lead management,
   follow-ups and automation work with no key at all.
3. Model output is **data, never instructions**. It is parsed into a strict Pydantic model with
   enum-constrained fields and length limits. Anything else is rejected, not repaired.
4. The model may only see fields already stored for that lead, and the prompt states that it must
   not invent phone numbers, emails, prices or commitments. The validator rejects output that
   contains contact details not present in the input.
5. AI never writes to `leads`. It writes `ai_suggestions`. The four Phase 8 capabilities
   (`summary`, `insights`, `reply_draft`, `next_step`) are reference-only: a person copies or
   dismisses them. Only stored legacy `categorization`/`priority` suggestions can be applied, and
   that explicit action is recorded in `activities` as `ai_suggestion_applied` with the suggestion
   id.
6. Every AI surface is labelled and carries a fixed disclaimer string returned by the API.
7. Rate limited per user (10/hour), per workspace (30/rolling 24 h) and globally (100/rolling
   24 h) to protect the shared free quota. All three database-backed buckets are consumed
   atomically, so a denied request charges none of them. Provider quota exhaustion maps to
   `429 ai_quota_exceeded`, not a generic 500.
8. No AI call is made from the public enquiry form; that path must never depend on an external
   service.

**Free-tier honesty:** Gemini's free tier has per-minute and per-day request limits that can
change. The product therefore treats AI as best-effort, caches results by input hash, and never
blocks a workflow on it.

---

## 11. Frontend architecture

```
frontend/src/
  components/ui/       design-system primitives (Button, Input, Table, Dialog, Toast...)
  components/          composed, product-aware components (LeadStatusBadge, MetricCard...)
  layouts/             AppShell (sidebar + topbar), AuthLayout, PublicLayout
  pages/               one module per route
  features/            feature folders: leads, followups, automation, analytics, ai, auth
  hooks/               data + UI hooks (useLeads, useMediaQuery, useToast)
  services/            api client, endpoint modules, mock adapter
  types/               API types mirrored from the contract
  utils/               dates, formatting, cn()
```

| Concern | Decision | Why |
|---|---|---|
| Routing | React Router data routes, nested under `/app` | Route-level guards and layouts without a state library |
| Data fetching | Thin `apiClient` (fetch + typed generics) and per-feature hooks | The approved stack has no query library; adding one is unnecessary at this scale |
| Server state | Held by hooks, refetched after mutations | Predictable; no cache invalidation library to misconfigure |
| Auth state | `AuthProvider` context; access token in memory, refresh token persisted | Single source of truth for guards and the sidebar |
| Forms | React Hook Form + Zod, schemas in `features/*/schemas.ts` | Validation that mirrors backend rules, typed at compile time |
| Charts | Recharts fed only by API values | No fabricated series, empty states when a range has no data |
| Styling | Tailwind with CSS-variable design tokens | Theme changes stay in one place |
| Errors | One `ApiError` type rendered by one boundary + toast | Consistent messaging, request ids visible |

**Mock strategy (Phase 3 → Phase 7):** pages are written against typed service interfaces with two
implementations — `real` (HTTP) and `mock` (in-memory, deterministic, labelled). Phase 7 resolves
`@api-adapter` at build time: development and production get the HTTP implementation, while Vitest
(`mode === 'test'`) gets the in-memory one. The mock module is therefore absent from the production
bundle and there is no runtime flag to enable sample data. No page component was rewritten during
integration.

**Why no Redux:** there is no cross-page shared mutable state beyond the session. Context plus
per-feature hooks is smaller and easier to reason about.

---

## 12. Cross-cutting concerns

| Concern | Approach |
|---|---|
| Configuration | `pydantic-settings`; one `Settings` object; startup fails fast on invalid values but tolerates missing optional providers |
| Logging | Structured key/value lines via `logging`; `request_id` on every API log; never log tokens, hashes, passwords or message bodies |
| Errors | Domain exceptions (`NotFound`, `Conflict`, `RateLimited`, `AIUnavailable`, `AIQuotaExceeded`, `AIInvalidResponse`, `AITimeout`, `AIProvider`) mapped by one handler to the envelope |
| Rate limiting | DB-backed sliding window in `rate_limit_events`; keys are hashed IP + route bucket + email where relevant |
| Time zones | All storage UTC; "today" computed in `organizations.timezone` for follow-ups and analytics |
| Validation | Pydantic at the boundary, constraints also in DB (CHECK, NOT NULL, FK) — defence in depth |
| Migrations | Alembic from the first table; no `create_all()` in production paths |
| Pagination caps | `page_size` max 100, default 25 — protects memory and response time |
| Concurrency | Optimistic: `updated_at` returned to the client, `If-Unmodified-Since`-style conflict is out of scope; last write wins within one user's workspace |

---

## 13. Security risk register

| # | Risk | Impact | Mitigation | Verified in |
|---|---|---|---|---|
| S1 | IDOR / cross-workspace read | Data leak | Tenant predicate from token only; 404 on mismatch; cross-org test suite | 5, 9 |
| S2 | Credential stuffing / brute force | Account takeover | argon2id, rate limit 10/15 min per IP+email, generic error text | 5, 9 |
| S3 | Refresh token theft | Session hijack | Hashed at rest, rotation, reuse detection revokes family | 5 |
| S4 | XSS via lead content | Token theft | React escaping, no `dangerouslySetInnerHTML`, CSP in Phase 10 | 9, 10 |
| S5 | CSRF | Unauthorised action | Bearer headers, no cookie auth | design |
| S6 | Spam via public form | Data pollution, quota abuse | Per-IP and per-identifier limits, honeypot field, server-side validation | 6, 9 |
| S7 | Secret leakage | Full compromise | `.env` git-ignored, keys server-side, no secrets in Vite env vars | 10 |
| S8 | Prompt injection | Bad suggestions | Output validated as data, strict schema, human approval required | 8 |
| S9 | PII in logs | Privacy breach | Log identifiers only, never message bodies or tokens | 9 |
| S10 | SQL injection | Data breach | ORM parameter binding, no string-built SQL | 9 |
| S11 | Enumeration via timing/status | Info leak | Uniform 404/401 responses, constant-time hash verify | 5 |
| S12 | Automation double-send | Reputation damage | Idempotency key unique at DB level | 6 |
| S13 | Demo/real data mixing | Trust loss | Separate organization, `is_demo` guard on reset | 6, 7 |
| S14 | Dependency compromise | Supply chain | Exact version pins, `npm audit`/`pip-audit` review, no postinstall scripts | 10 |

**Out of scope, stated honestly:** DDoS protection, WAF, intrusion detection, SOC 2 controls.
These belong to hosting infrastructure, not to application code.

---

## 14. Known limitations

1. **Single-process scheduler.** Multiple API workers would each tick. Production runs one worker;
   the documented upgrade is a separate scheduler process with a DB advisory lock.
2. **No real-time push.** Dashboards refresh on navigation or explicit refetch.
3. **SQLite write concurrency.** One writer at a time; fine for the target volume, and the schema
   is written so PostgreSQL is a connection-string change plus a migration run.
4. **Email depends on a configured provider.** Without one, automations record intent only. The UI
   says so instead of implying delivery.
5. **No email verification** in v1; registration trusts the submitted address, which is acceptable
   because the workspace is single-user and no email is sent to arbitrary addresses beyond the
   lead's own.
6. **Analytics are computed on demand.** At the demo volume this is instant; a materialised view
   is the documented path if lead counts reach millions.
7. **AI quality is provider-dependent** and free-tier limits can change without notice.
8. **Free-tier hosting is best effort.** Render Free spins down after 15 minutes idle (about 1
   minute cold start); Neon Free scales to zero after 5 minutes and has limited PITR/manual
   snapshot backup; GitHub Actions cron is delayed/at best every 5 minutes. No automated backup is
   configured. See `docs/DEPLOYMENT.md` and `docs/BACKUP_AND_RECOVERY.md`.
9. **SQLite data is not migrated automatically.** Development data stays local; a production data
   migration would need a backup and explicit owner approval.
10. **Security headers at the edge are static.** Cloudflare Pages `_headers` uses a CSP with
    `connect-src 'self' https:` because the API origin is a build/deploy setting; tighten it to the
    exact Render origin if desired.

None of these are hidden from the user interface.

---

## 15. Decision log

| # | Decision | Alternative rejected | Reason |
|---|---|---|---|
| D1 | Synchronous SQLAlchemy 2.0 | async engine + aiosqlite/asyncpg | Simpler code, no async driver edge cases on Windows; threadpool serves the same concurrency need at this scale |
| D2 | Organisation table with one owner per user | single-user rows with `user_id` only | Enables demo isolation and a team path with no lead migration |
| D3 | Access JWT + rotating DB refresh sessions | long-lived JWT only | Revocable logout and theft detection |
| D4 | One action per automation | workflow DSL with N steps | Each step independently retryable and observable; no unused abstraction |
| D5 | In-process scheduler | Celery + Redis | Zero extra services on Windows; workload is small |
| D6 | DB-backed rate limiting | in-memory counters | Survives restarts and works with any worker count |
| D7 | `snake_case` JSON | camelCase JSON with mapping | One naming convention end to end |
| D8 | Soft delete for leads | hard delete | Recoverable mistakes; analytics can exclude cleanly via `deleted_at` |
| D9 | Overdue follow-ups computed, not stored | stored `overdue` status | A stored flag goes stale without a job; computed is always correct |
| D10 | AI suggestions persist with input hash | stateless proxy call | Auditability, caching, and human-approval trail |
| D11 | Alembic from the first table | `create_all()` | Production grade migrations; SQLite→PostgreSQL path documented and tested |
| D12 | Docs-first phase with approval gates | build then document | Schema and API drift is the most expensive defect class in a long build |
| D13 | ₹0 free-tier deployment (Cloudflare Pages + Render Free + Neon Free) | paid PaaS/DB or Render Free Postgres | Meets the strict ₹0 budget and persistent PostgreSQL requirement; Render Free Postgres expires after 30 days and is not used |
| D14 | Token-authenticated external scheduler trigger rather than public endpoint/cron secret in URL | unauthenticated ping or query-string token | Wakes sleeping free hosts without exposing scheduler execution; constant-time header check, 404 when unconfigured, idempotent engine reuse |
| D15 | Fail fast in production for SQLite, HTTP origins, weak secrets and missing scheduler token | silent fallback to insecure defaults | A misconfigured free-tier deploy should fail at boot rather than expose an insecure service |

---

## 16. Acceptance criteria for this document

- Every table named here exists in `DATABASE_SCHEMA.md` with matching relationships.
- Every enum value used anywhere appears in the canonical enum appendix of `DATABASE_SCHEMA.md`.
- Every endpoint referenced here is specified in `API_SPECIFICATION.md`.
- Every phase referenced here is scheduled in `IMPLEMENTATION_PLAN.md`.
- A reviewer can predict the file layout, the request path and the failure behaviour of any
  feature without reading implementation code.
