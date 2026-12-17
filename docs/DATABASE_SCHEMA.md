# Database Schema — LeadFlow AI

**Status:** Living document; current through the production-hardening changes
**Version:** 1.1
**Last updated:** 2026-12-16
**Target:** SQLite 3.4x in development, PostgreSQL 15+ in production, via SQLAlchemy 2.0 + Alembic

This document is normative. Column names, types and constraints here are what the ORM models
must produce in Phase 4 and what the API responses must expose in Phase 5.

---

## 1. Conventions

| Topic | Rule | Why |
|---|---|---|
| Primary keys | `id` UUIDv4, stored with SQLAlchemy `Uuid(as_uuid=True)` | Portable to both engines; no leaking sequential counts |
| Timestamps | `TIMESTAMP WITH TIME ZONE`, always UTC, `created_at`/`updated_at` | One representation; formatting is a frontend concern |
| Naming | `snake_case`, plural table names, singular column names | Matches JSON payloads exactly |
| Enums | `VARCHAR(n)` + `CHECK` constraint, mirrored by a Python `StrEnum` | Portable: PostgreSQL native enums are painful to alter; adding a value is a one-line migration |
| Money | Not used in v1 | No billing |
| JSON | SQLAlchemy `JSON` type (JSONB on PostgreSQL, JSON1 on SQLite) | Free-form config and AI output only, never queried relationally |
| Booleans | `BOOLEAN NOT NULL DEFAULT ...` | Never nullable — three-state booleans cause bugs |
| Tenant column | `organization_id` on every tenant table, including children | Single predictable isolation predicate |
| Deletes | `leads` soft delete via `deleted_at`; everything else hard delete with FK cascade | Recovery for the important entity; no orphan growth elsewhere |
| Text lengths | Enforced in both Pydantic and column length | Defence in depth |
| Nullable | Only where the domain truly allows absence | `NOT NULL` by default |

**Referential actions:** children of a lead (`lead_notes`, `follow_ups`, `ai_suggestions`)
`ON DELETE CASCADE`. Audit-ish rows (`activities`, `notifications`, `automation_runs`) keep their
history and `SET NULL` for the lead/run reference. The operational tables `email_suppressions` and
`idempotency_keys` are documented in §3.14 and §3.15.

---

## 2. Entity–relationship diagram

```mermaid
erDiagram
    ORGANIZATIONS {
        uuid id PK
        varchar name
        varchar slug UK
        varchar timezone
        varchar public_form_key UK
        boolean is_demo
    }
    USERS {
        uuid id PK
        uuid organization_id FK
        varchar email UK
        varchar password_hash
        varchar role
        boolean is_active
    }
    SESSIONS {
        uuid id PK
        uuid user_id FK
        uuid family_id
        char refresh_token_hash UK
        timestamptz expires_at
        timestamptz revoked_at
    }
    PASSWORD_RESET_TOKENS {
        uuid id PK
        uuid user_id FK
        char token_hash UK
        timestamptz expires_at
        timestamptz used_at
    }
    LEADS {
        uuid id PK
        uuid organization_id FK
        uuid owner_id FK
        varchar name
        varchar email
        varchar phone
        varchar course_interest
        varchar source
        varchar status
        varchar priority
        int enquiry_count
        timestamptz last_activity_at
        timestamptz deleted_at
    }
    LEAD_NOTES {
        uuid id PK
        uuid lead_id FK
        uuid author_id FK
        text body
    }
    FOLLOW_UPS {
        uuid id PK
        uuid lead_id FK
        timestamptz due_at
        varchar status
        timestamptz completed_at
    }
    ACTIVITIES {
        uuid id PK
        uuid lead_id FK
        varchar actor_type
        varchar type
        varchar summary
        json metadata
    }
    AUTOMATIONS {
        uuid id PK
        uuid organization_id FK
        varchar key
        varchar trigger
        varchar action_type
        boolean is_enabled
        json config
    }
    AUTOMATION_RUNS {
        uuid id PK
        uuid automation_id FK
        uuid lead_id FK
        varchar status
        char idempotency_key UK
        smallint attempt_count
    }
    NOTIFICATIONS {
        uuid id PK
        uuid automation_run_id FK
        uuid lead_id FK
        varchar recipient
        varchar status
    }
    AI_SUGGESTIONS {
        uuid id PK
        uuid lead_id FK
        varchar kind
        varchar status
        json content
        char input_hash
    }
    RATE_LIMIT_EVENTS {
        bigint id PK
        varchar bucket
        timestamptz created_at
    }

    ORGANIZATIONS ||--o{ USERS : "members"
    ORGANIZATIONS ||--o{ LEADS : "owns"
    ORGANIZATIONS ||--o{ AUTOMATIONS : "configures"
    USERS ||--o{ SESSIONS : "authenticates"
    USERS ||--o{ PASSWORD_RESET_TOKENS : "requests"
    USERS ||--o{ LEADS : "owns"
    LEADS ||--o{ LEAD_NOTES : "has"
    LEADS ||--o{ FOLLOW_UPS : "has"
    LEADS ||--o{ ACTIVITIES : "logs"
    LEADS ||--o{ AI_SUGGESTIONS : "generates"
    LEADS ||--o{ NOTIFICATIONS : "receives"
    AUTOMATIONS ||--o{ AUTOMATION_RUNS : "executes"
    AUTOMATION_RUNS ||--o{ NOTIFICATIONS : "produces"
```

---

## 3. Table specifications

Legend: **PK** primary key, **FK** foreign key, **UK** unique, **NN** not null.
All tables carry `id`, `created_at`, `updated_at` unless explicitly stated.

### 3.1 `organizations`

The workspace boundary. Every tenant-owned row points here.

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | ✔ | uuid4 | PK |
| `name` | VARCHAR(120) | ✔ | — | Internal name, e.g. "Sharma Academy" |
| `display_name` | VARCHAR(120) | | `name` | Public heading on the enquiry form |
| `slug` | VARCHAR(80) | ✔ | — | UK, lowercase `[a-z0-9-]` |
| `timezone` | VARCHAR(64) | ✔ | `'Asia/Kolkata'` | IANA name; drives "today" for follow-ups and analytics |
| `notify_email` | VARCHAR(254) | | NULL | Owner alert destination; falls back to the owner's email |
| `public_form_key` | VARCHAR(64) | ✔ | — | UK, URL-safe 32-byte token; authorises the public form |
| `is_demo` | BOOLEAN | ✔ | `false` | Gates `POST /demo/reset` |
| `created_at`, `updated_at` | TIMESTAMPTZ | ✔ | now() | |

Indexes: `uq_organizations_slug (slug)`, `uq_organizations_public_form_key (public_form_key)`.

### 3.2 `users`

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | ✔ | uuid4 | PK |
| `organization_id` | UUID | ✔ | — | FK → organizations `ON DELETE CASCADE` |
| `name` | VARCHAR(120) | ✔ | — | Display name |
| `email` | VARCHAR(254) | ✔ | — | Stored lowercased/trimmed. UK |
| `password_hash` | VARCHAR(255) | ✔ | — | argon2id encoded string, includes salt and params |
| `role` | VARCHAR(20) | ✔ | `'owner'` | CHECK `owner` only in v1; schema allows future values |
| `is_active` | BOOLEAN | ✔ | `true` | `false` blocks login |
| `last_login_at` | TIMESTAMPTZ | | NULL | Set on successful login only |
| `created_at`, `updated_at` | TIMESTAMPTZ | ✔ | now() | |

Indexes: `uq_users_email (email)`, `ix_users_organization_id (organization_id)`.

Email uniqueness is global, not per organization, because login uses email without a workspace
hint. Stated trade-off: two institutes cannot both register `admin@…`; acceptable for v1 and
documented in `PROJECT_PROGRESS.md`.

### 3.3 `sessions`

Refresh-token state. One row per issued refresh token.

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | ✔ | uuid4 | PK; also the session id |
| `user_id` | UUID | ✔ | — | FK → users `ON DELETE CASCADE` |
| `organization_id` | UUID | ✔ | — | Denormalised for tenant scoping without a join |
| `family_id` | UUID | ✔ | — | Shared by a rotation chain; reuse revokes the family |
| `refresh_token_hash` | CHAR(64) | ✔ | — | UK, lowercase SHA-256 hex of the opaque token |
| `expires_at` | TIMESTAMPTZ | ✔ | — | 7 days after issue |
| `revoked_at` | TIMESTAMPTZ | | NULL | Set on logout, rotation or reuse detection |
| `replaced_by_id` | UUID | | NULL | FK → sessions, rotation chain for debugging |
| `user_agent` | VARCHAR(255) | | NULL | Truncated raw header, for the user's own session view (future) |
| `ip_hash` | CHAR(64) | | NULL | SHA-256 of IP with a server-side salt; no raw IP at rest |
| `last_used_at` | TIMESTAMPTZ | | NULL | Updated on refresh |
| `created_at` | TIMESTAMPTZ | ✔ | now() | No `updated_at` — sessions are immutable except revoke/use |

Indexes: `uq_sessions_refresh_token_hash (refresh_token_hash)`, `ix_sessions_user_revoked (user_id, revoked_at)`, `ix_sessions_family (family_id)`.

### 3.4 `password_reset_tokens`

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | ✔ | uuid4 | PK |
| `user_id` | UUID | ✔ | — | FK → users `ON DELETE CASCADE` |
| `token_hash` | CHAR(64) | ✔ | — | UK, SHA-256 of the emailed token |
| `expires_at` | TIMESTAMPTZ | ✔ | — | 30 minutes |
| `used_at` | TIMESTAMPTZ | | NULL | Single use |
| `created_at` | TIMESTAMPTZ | ✔ | now() | |

Index: `uq_password_reset_tokens_hash (token_hash)`, `ix_password_reset_tokens_user (user_id, expires_at)`.

### 3.5 `leads`

The core entity.

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | ✔ | uuid4 | PK |
| `organization_id` | UUID | ✔ | — | FK → organizations `ON DELETE CASCADE` |
| `name` | VARCHAR(120) | ✔ | — | Person's name |
| `email` | VARCHAR(254) | | NULL | Lowercased; required unless phone present |
| `phone` | VARCHAR(32) | | NULL | Digits, optional leading `+`; required unless email present |
| `course_interest` | VARCHAR(120) | | NULL | Free text, suggested values from `/meta` |
| `preferred_contact_method` | VARCHAR(16) | | NULL | CHECK in `CONTACT_METHOD` |
| `message` | TEXT | | NULL | Enquiry body, max 2000 chars enforced in the schema layer |
| `source` | VARCHAR(20) | ✔ | `'website_form'` | CHECK in `LEAD_SOURCE` |
| `status` | VARCHAR(20) | ✔ | `'new'` | CHECK in `LEAD_STATUS` |
| `priority` | VARCHAR(10) | ✔ | `'medium'` | CHECK in `LEAD_PRIORITY` |
| `owner_id` | UUID | | NULL | FK → users `ON DELETE SET NULL`; assigned staff member |
| `enquiry_count` | INTEGER | ✔ | `1` | Incremented when a repeat enquiry is merged |
| `last_contacted_at` | TIMESTAMPTZ | | NULL | Set when status leaves `new` or a follow-up completes |
| `last_activity_at` | TIMESTAMPTZ | ✔ | now() | Denormalised for inactive detection and list sorting |
| `converted_at` | TIMESTAMPTZ | | NULL | Set on transition into `converted`, cleared when leaving |
| `deleted_at` | TIMESTAMPTZ | | NULL | Soft delete; excluded from all default queries |
| `created_at`, `updated_at` | TIMESTAMPTZ | ✔ | now() | |

Checks:

```sql
CHECK (email IS NOT NULL OR phone IS NOT NULL)
CHECK (status IN ('new','contacted','qualified','converted','lost','archived'))
CHECK (priority IN ('low','medium','high','urgent'))
CHECK (source IN ('website_form','referral','walk_in','phone','whatsapp','social','event','other'))
CHECK (preferred_contact_method IS NULL OR preferred_contact_method IN ('email','phone','whatsapp','sms'))
CHECK (enquiry_count >= 1)
```

Indexes:

| Index | Columns | Serves |
|---|---|---|
| `ix_leads_org_created` | `(organization_id, created_at DESC)` | List default sort, trends |
| `ix_leads_org_status` | `(organization_id, status)` | Status filters, dashboard counts |
| `ix_leads_org_priority` | `(organization_id, priority)` | Priority filters |
| `ix_leads_org_source` | `(organization_id, source)` | Source distribution |
| `ix_leads_org_owner` | `(organization_id, owner_id)` | Assignment filter |
| `ix_leads_org_email` | `(organization_id, email)` | Duplicate detection |
| `ix_leads_org_phone` | `(organization_id, phone)` | Duplicate detection |
| `ix_leads_org_last_activity` | `(organization_id, last_activity_at)` | Inactive scan |
| `ix_leads_org_deleted` | `(organization_id, deleted_at)` | Exclusion predicate |

`course_interest` is deliberately not indexed: it is grouped only in one analytics query over a
small row count, and a free-text column benefits little from an index.

### 3.6 `lead_notes`

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | ✔ | uuid4 | PK |
| `organization_id` | UUID | ✔ | — | FK → organizations `ON DELETE CASCADE` |
| `lead_id` | UUID | ✔ | — | FK → leads `ON DELETE CASCADE` |
| `author_id` | UUID | | NULL | FK → users `ON DELETE SET NULL` |
| `body` | TEXT | ✔ | — | 1–4000 chars, validated in Pydantic |
| `created_at`, `updated_at` | TIMESTAMPTZ | ✔ | now() | `updated_at` changes on edit |

Index: `ix_lead_notes_lead_created (lead_id, created_at DESC)`.

Deletion is a hard delete; the activity trail keeps a `note_deleted` entry with the note id and no
body, so history shows that something was removed without retaining the content.

### 3.7 `follow_ups`

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | ✔ | uuid4 | PK |
| `organization_id` | UUID | ✔ | — | FK → organizations `ON DELETE CASCADE` |
| `lead_id` | UUID | ✔ | — | FK → leads `ON DELETE CASCADE` |
| `assigned_to` | UUID | | NULL | FK → users `ON DELETE SET NULL`; defaults to the creating user when omitted |
| `notes` | TEXT | | NULL | Max 1000 chars |
| `due_at` | TIMESTAMPTZ | ✔ | — | Must be in the future at creation (`FOLLOW_UP_MIN_LEAD_MINUTES`, default 5) |
| `status` | VARCHAR(16) | ✔ | `'pending'` | CHECK in `FOLLOW_UP_STATUS` |
| `completed_at` | TIMESTAMPTZ | | NULL | Set with `status='completed'` |
| `created_by` | UUID | | NULL | FK → users `ON DELETE SET NULL` |
| `created_at`, `updated_at` | TIMESTAMPTZ | ✔ | now() | |

Checks:

```sql
CHECK (status IN ('pending','completed','cancelled'))
CHECK (status <> 'completed' OR completed_at IS NOT NULL)
```

**No `overdue` status.** "Overdue" is derived: `status = 'pending' AND due_at < now()`. A stored
flag would need a job to stay correct and would still be wrong between runs.

Indexes:

| Index | Columns | Serves |
|---|---|---|
| `ix_follow_ups_org_status_due` | `(organization_id, status, due_at)` | Today / overdue / upcoming buckets |
| `ix_follow_ups_lead_status` | `(lead_id, status)` | Lead detail panel, inactive guard |
| `ix_follow_ups_assignee_due` | `(assigned_to, status, due_at)` | "My follow-ups" |
| `uq_follow_ups_pending_lead` | `(lead_id) WHERE status='pending'` (partial unique) | One pending follow-up per lead |

### 3.8 `activities`

Append-only audit trail. No API updates or deletes this table.

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | ✔ | uuid4 | PK |
| `organization_id` | UUID | ✔ | — | FK → organizations `ON DELETE CASCADE` |
| `lead_id` | UUID | | NULL | FK → leads `ON DELETE SET NULL`; null for workspace-level events |
| `actor_type` | VARCHAR(12) | ✔ | — | CHECK in `ACTOR_TYPE` |
| `actor_user_id` | UUID | | NULL | FK → users `ON DELETE SET NULL`; set when `actor_type='user'` |
| `actor_label` | VARCHAR(120) | | NULL | Human label when there is no user row ("System", automation name) |
| `type` | VARCHAR(40) | ✔ | — | CHECK in `ACTIVITY_TYPE` |
| `summary` | VARCHAR(255) | ✔ | — | Pre-rendered, human-readable line; contains no secrets |
| `metadata` | JSON | | NULL | Structured extras: `{from, to}`, ids, provider status |
| `created_at` | TIMESTAMPTZ | ✔ | now() | No `updated_at` |

Indexes: `ix_activities_lead_created (lead_id, created_at DESC)`, `ix_activities_org_created (organization_id, created_at DESC)`.

### 3.9 `automations`

Configuration, one row per rule per workspace.

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | ✔ | uuid4 | PK |
| `organization_id` | UUID | ✔ | — | FK → organizations `ON DELETE CASCADE` |
| `key` | VARCHAR(60) | ✔ | — | Stable identifier, UK with organization. CHECK in `AUTOMATION_KEY` |
| `name` | VARCHAR(120) | ✔ | — | User-facing label |
| `description` | VARCHAR(255) | | NULL | Explanation shown in the Automation Center |
| `trigger` | VARCHAR(30) | ✔ | — | CHECK in `AUTOMATION_TRIGGER` |
| `action_type` | VARCHAR(30) | ✔ | — | CHECK in `AUTOMATION_ACTION` |
| `config` | JSON | ✔ | `{}` | Per-key schema below |
| `is_enabled` | BOOLEAN | ✔ | `true` | Toggled by the owner |
| `created_at`, `updated_at` | TIMESTAMPTZ | ✔ | now() | |

Indexes: `uq_automations_org_key (organization_id, key)`, `ix_automations_org_trigger_enabled (organization_id, trigger, is_enabled)`.

Config contracts (validated by Pydantic in Phase 6):

| `key` | `trigger` | `action_type` | `config` |
|---|---|---|---|
| `new_lead_acknowledgement` | `lead_created` | `send_email` | `{ subject_template, body_template }` |
| `owner_new_lead_alert` | `lead_created` | `send_email` | `{ subject_template, body_template }` (sent to `notify_email`) |
| `follow_up_reminder` | `follow_up_due` | `send_email` | `{ subject_template, body_template, max_reminders }` |
| `inactive_lead_detection` | `lead_inactive` | `create_follow_up` | `{ inactive_after_days, due_in_days, notes_template }` |
| `status_change_notification` | `lead_status_changed` | `send_email` | `{ subject_template, body_template, notify_on: [statuses] }` |

Templates may only interpolate a fixed allow-list of variables (`lead_name`, `course_interest`,
`organization_name`, `owner_name`, `follow_up_due`). Unknown variables are rejected when the
config is saved, not silently rendered empty.

### 3.10 `automation_runs`

Execution log and idempotency ledger. Append-only after terminal state.

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | ✔ | uuid4 | PK |
| `organization_id` | UUID | ✔ | — | FK → organizations `ON DELETE CASCADE` |
| `automation_id` | UUID | ✔ | — | FK → automations `ON DELETE CASCADE` |
| `lead_id` | UUID | | NULL | FK → leads `ON DELETE SET NULL` |
| `follow_up_id` | UUID | | NULL | FK → follow_ups `ON DELETE SET NULL`; set for reminder runs |
| `trigger` | VARCHAR(30) | ✔ | — | CHECK in `AUTOMATION_TRIGGER`, copied at fire time |
| `status` | VARCHAR(12) | ✔ | `'queued'` | CHECK in `RUN_STATUS` |
| `attempt_count` | SMALLINT | ✔ | `0` | Max 3 |
| `idempotency_key` | CHAR(64) | ✔ | — | UK; SHA-256 hex of the key material |
| `scheduled_for` | TIMESTAMPTZ | | NULL | Retry time; null = eligible immediately |
| `skip_reason` | VARCHAR(60) | | NULL | `duplicate`, `disabled`, `no_provider`, `lead_archived`, `no_recipient` |
| `error_code` | VARCHAR(60) | | NULL | `provider_timeout`, `provider_rejected`, `validation_error` |
| `error_message` | VARCHAR(500) | | NULL | Sanitised; never contains credentials or bodies |
| `started_at` | TIMESTAMPTZ | | NULL | |
| `finished_at` | TIMESTAMPTZ | | NULL | |
| `created_at` | TIMESTAMPTZ | ✔ | now() | |

**`uq_automation_runs_idempotency_key (idempotency_key)` is the duplicate-send guard.** The
executor relies on the unique constraint, not on a pre-read check, so two concurrent workers
cannot both win.

Indexes: `ix_runs_org_created (organization_id, created_at DESC)`, `ix_runs_automation_created (automation_id, created_at DESC)`, `ix_runs_status_scheduled (status, scheduled_for)`.

### 3.11 `notifications`

Delivery record. One row per attempt that reached the "send" step.

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | ✔ | uuid4 | PK |
| `organization_id` | UUID | ✔ | — | FK → organizations `ON DELETE CASCADE` |
| `lead_id` | UUID | | NULL | FK → leads `ON DELETE SET NULL` |
| `automation_run_id` | UUID | | NULL | FK → automation_runs `ON DELETE SET NULL` |
| `channel` | VARCHAR(16) | ✔ | `'email'` | CHECK `email` only in v1 |
| `recipient` | VARCHAR(254) | ✔ | — | Address actually used |
| `subject` | VARCHAR(200) | | NULL | Rendered subject |
| `body_preview` | VARCHAR(500) | | NULL | First 500 chars; full body is not stored |
| `status` | VARCHAR(16) | ✔ | `'queued'` | CHECK in `NOTIFICATION_STATUS` |
| `provider` | VARCHAR(40) | | NULL | `smtp`, `resend`, or null |
| `provider_message_id` | VARCHAR(120) | | NULL | Returned by the provider |
| `error_message` | VARCHAR(500) | | NULL | Sanitised |
| `sent_at` | TIMESTAMPTZ | | NULL | |
| `created_at` | TIMESTAMPTZ | ✔ | now() | |

Status meanings: `queued` created, `sent` provider accepted (2xx), `failed` provider rejected or
delivery status unknown, `suppressed` intentionally not sent (disabled, no recipient, archived
lead, recipient on the suppression list, or a daily recipient/workspace/global cap reached), and
`logged` no provider configured — the automation ran and the intent is recorded, nothing was
transmitted.

Indexes: `ix_notifications_org_created (organization_id, created_at DESC)`, `ix_notifications_status (status)`, `ix_notifications_lead (lead_id)`.

### 3.12 `ai_suggestions`

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | ✔ | uuid4 | PK |
| `organization_id` | UUID | ✔ | — | FK → organizations `ON DELETE CASCADE` |
| `lead_id` | UUID | ✔ | — | FK → leads `ON DELETE CASCADE` |
| `kind` | VARCHAR(20) | ✔ | — | CHECK in `AI_KIND` |
| `status` | VARCHAR(12) | ✔ | `'ready'` | CHECK in `AI_STATUS` |
| `provider` | VARCHAR(40) | | NULL | `gemini` |
| `model` | VARCHAR(80) | | NULL | Exact model id used, e.g. `gemini-…` |
| `input_hash` | CHAR(64) | ✔ | — | SHA-256 of the canonicalised prompt inputs; enables caching |
| `content` | JSON | ✔ | — | Validated per-kind payload (below) |
| `latency_ms` | INTEGER | | NULL | Observed call latency |
| `error_code` | VARCHAR(60) | | NULL | Set when `status='failed'` |
| `created_by` | UUID | | NULL | FK → users `ON DELETE SET NULL` |
| `applied_at` | TIMESTAMPTZ | | NULL | Set when a human applies it |
| `created_at` | TIMESTAMPTZ | ✔ | now() | No `updated_at`; status transitions only |

Content shapes (strictly validated):

```jsonc
// summary
{ "summary": "...", "key_points": ["..."], "next_step": "..." }
// insights
{ "headline": "...", "observations": ["..."], "risks": ["..."], "recommended_focus": "..." }
// next_step
{ "next_step": "...", "rationale": "...", "urgency": "medium" }
// reply_draft
{ "subject": "...", "body": "...", "tone": "professional" }
// legacy, stored-only
// categorization
{ "course_category": "JEE", "priority": "high", "confidence": 0.82, "rationale": "..." }
// priority
{ "priority": "urgent", "confidence": 0.7, "rationale": "..." }
```

Indexes: `ix_ai_lead_kind_created (lead_id, kind, created_at DESC)`, `ix_ai_org_created (organization_id, created_at DESC)`, `ix_ai_input_hash (input_hash)`.

### 3.13 `rate_limit_events`

Generic sliding-window counter store.

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | BIGINT | ✔ | identity | PK; high volume, no UUID needed |
| `bucket` | VARCHAR(160) | ✔ | — | e.g. `enquiry:ip:<hash>`, `login:ip+email:<hash>`, `ai:user:<id>` |
| `created_at` | TIMESTAMPTZ | ✔ | now() | Event time |

Index: `ix_rate_limit_bucket_created (bucket, created_at)`. A maintenance step on each scheduler
tick deletes rows older than 24 hours. Email-cap buckets share this table
(`email:recipient:<hash>`, `email:workspace:<id>`, `email:global`).

### 3.14 `email_suppressions`

Persisted suppression list. A row stops all automated delivery to that address, either for one
workspace (`organization_id` set) or globally (`organization_id` NULL).

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | yes | uuid4 | PK |
| `organization_id` | UUID |  | NULL | FK → organizations `ON DELETE CASCADE`; NULL = global |
| `email` | VARCHAR(254) | yes | — | Normalised lowercase address |
| `reason` | VARCHAR(40) | yes | `manual` | e.g. `manual`, `bounce`, `complaint` |
| `created_at` | TIMESTAMPTZ | yes | now() | |

Partial unique indexes make suppression idempotent per scope:
`uq_email_suppressions_org_email (organization_id, email) WHERE organization_id IS NOT NULL` and
`uq_email_suppressions_global_email (email) WHERE organization_id IS NULL`. There is also
`ix_email_suppressions_created (created_at)`.

### 3.15 `idempotency_keys`

Client-supplied retry keys for `POST /leads` and public enquiries. The unique
`(organization_id, endpoint, key)` constraint is the concurrency guard.

| Column | Type | NN | Default | Notes |
|---|---|---|---|---|
| `id` | UUID | yes | uuid4 | PK |
| `organization_id` | UUID | yes | — | FK → organizations `ON DELETE CASCADE` |
| `endpoint` | VARCHAR(80) | yes | — | Stable route identifier |
| `key` | VARCHAR(128) | yes | — | Validated client header value |
| `request_hash` | CHAR(64) | yes | — | SHA-256 of the canonical request body |
| `response_status` | INTEGER | yes | `0` | `0` = reserved/in progress; otherwise the replay status |
| `response_body` | JSON |  | NULL | Stored `201` body for replay |
| `created_at` | TIMESTAMPTZ | yes | now() | |
| `expires_at` | TIMESTAMPTZ | yes | — | Replay window (`IDEMPOTENCY_TTL_HOURS`, default 24 h) |

Index: `ix_idempotency_expires (expires_at)`; the scheduler purges expired rows.

---

## 4. Canonical enum reference

Every value below is the **only** permitted set. API docs, TypeScript unions and tests must use
these exact strings.

| Enum | Permitted values |
|---|---|
| `LEAD_STATUS` | `new`, `contacted`, `qualified`, `converted`, `lost`, `archived` |
| `LEAD_PRIORITY` | `low`, `medium`, `high`, `urgent` |
| `LEAD_SOURCE` | `website_form`, `referral`, `walk_in`, `phone`, `whatsapp`, `social`, `event`, `other` |
| `CONTACT_METHOD` | `email`, `phone`, `whatsapp`, `sms` |
| `FOLLOW_UP_STATUS` | `pending`, `completed`, `cancelled` |
| `ACTOR_TYPE` | `user`, `system`, `automation`, `ai` |
| `ACTIVITY_TYPE` | `lead_created`, `lead_updated`, `status_changed`, `priority_changed`, `owner_changed`, `note_added`, `note_updated`, `note_deleted`, `follow_up_scheduled`, `follow_up_rescheduled`, `follow_up_completed`, `follow_up_cancelled`, `automation_run`, `notification_sent`, `notification_failed`, `ai_suggestion_generated`, `ai_suggestion_applied`, `lead_archived`, `lead_restored`, `duplicate_enquiry` |
| `AUTOMATION_KEY` | `new_lead_acknowledgement`, `owner_new_lead_alert`, `follow_up_reminder`, `inactive_lead_detection`, `status_change_notification` |
| `AUTOMATION_TRIGGER` | `lead_created`, `lead_status_changed`, `follow_up_due`, `lead_inactive` |
| `AUTOMATION_ACTION` | `send_email`, `create_follow_up` |
| `RUN_STATUS` | `queued`, `running`, `succeeded`, `failed`, `skipped` |
| `NOTIFICATION_STATUS` | `queued`, `sent`, `failed`, `suppressed`, `logged` |
| `AI_KIND` | `summary`, `insights`, `reply_draft`, `next_step`, `categorization`, `priority` |
| `AI_STATUS` | `ready`, `applied`, `dismissed`, `failed` |
| `USER_ROLE` | `owner` |

### Lead status transitions

Enforced in `services/leads.py`; invalid transitions return `409 invalid_transition`.

```mermaid
stateDiagram-v2
    [*] --> new
    new --> contacted
    new --> lost
    contacted --> qualified
    contacted --> lost
    qualified --> converted
    qualified --> lost
    lost --> contacted: reopen
    converted --> contacted: correction
    new --> archived
    contacted --> archived
    qualified --> archived
    converted --> archived
    lost --> archived
    archived --> new: restore
```

Rules:

- Entering `converted` sets `converted_at`; leaving it clears `converted_at`.
- Entering `archived` is the same operation as soft delete via the UI; `archived` and
  `deleted_at` are distinct: `archived` is a user-visible state, `deleted_at` hides the row.
- Any transition to `contacted` or beyond sets `last_contacted_at` if it is null.
- Every transition writes an activity row.

### Follow-up transitions

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> completed: complete
    pending --> cancelled: cancel
    completed --> pending: reopen
    cancelled --> [*]
```

- Completion sets `completed_at` and updates the lead's `last_contacted_at`.
- Rescheduling a pending follow-up changes `due_at` and logs `follow_up_rescheduled`; the
  reminder idempotency key includes `due_at`, so a new reminder is legitimately sent.
- A completed or cancelled follow-up never generates reminders.

---

## 5. Integrity rules enforced in the application layer

These cannot be expressed cleanly as column constraints, so they are service-level rules and have
dedicated tests:

1. `leads.owner_id` must belong to the same organization (validated on assignment).
2. `follow_ups.assigned_to` must belong to the same organization.
3. A lead may not have two `pending` follow-ups at the same instant (the UI offers reschedule
   instead of a second create). Enforced by an application check plus the partial unique index
   `uq_follow_ups_pending_lead` on both SQLite and PostgreSQL.
4. `automations.key` must match one of the five known keys, with the trigger and action fixed by
   the table in §3.9.
5. `automation_runs.idempotency_key` is derived, never client-supplied.
6. `ai_suggestions.content` must match the shape for its `kind`; a rejected payload is stored with
   `status='failed'` and an error code, never with partial content.
7. Soft-deleted leads are invisible to list, detail, follow-up and automation queries.
8. `organizations.is_demo` may not be changed through any API.

---

## 6. Portability: SQLite → PostgreSQL

| Concern | Handling |
|---|---|
| UUID storage | SQLAlchemy generic `Uuid` → `UUID` on PostgreSQL, `CHAR(32)` on SQLite |
| Timestamps | `DateTime(timezone=True)`; SQLite stores ISO strings, PostgreSQL stores `timestamptz`. Always read/write aware UTC datetimes |
| JSON | `JSON` type → JSONB on PostgreSQL; app never relies on JSON operators, only whole-document reads |
| Auto-increment | `Identity()` on PostgreSQL, `AUTOINCREMENT` on SQLite |
| Case-insensitive email | Emails are normalised (lowercased, trimmed) before storage; comparison is exact. No `citext` dependency |
| Partial unique index | Created with both `sqlite_where` and `postgresql_where` so `uq_follow_ups_pending_lead` works identically on both engines |
| Boolean defaults | `server_default=text("0"/"false")` supplied explicitly per dialect |

**Rule:** no raw SQL in feature code. The only dialect-specific code is inside migrations and the
small `database/types.py` helper. Phase 10 runs the full test suite against PostgreSQL before
claiming production readiness.

---

## 7. Migrations

- Alembic initialised in Phase 4; `alembic/versions/` committed. Current head:
  `0003_phase8_ai_kinds` (Phase 4 baseline `0001_initial_schema`, Phase 6
  `0002_phase6_pending_follow_up_unique`).
- One migration per logical change, named `NNNN_<verb>_<object>`.
- `alembic upgrade head` is the only way to create the schema outside tests.
- Tests build the schema from migrations, not `Base.metadata.create_all()`, so a broken migration
  fails the suite.
- Downgrades are written for reversible changes; destructive ones are marked and documented.

---

## 8. Seed and demo data

Seeding is explicit, idempotent and separate from migrations. **No seeding command is implemented in
this build** — Phase 10 adds it. Until then a fresh workspace starts empty, and any figures in the
UI are computed from records created through the app or public form.

| Dataset | Contents | Guard |
|---|---|---|
| `bootstrap_demo` | 1 demo organization (`is_demo=true`), 1 demo user, 5 automations, 248 leads, ~320 follow-ups, notes, activities, a handful of AI suggestions | Refuses to run if any demo organization already exists unless `--force` |
| `bootstrap_local` | Real-shaped but empty workspace for manual testing | Development only |

Planned determinism (Phase 10): a fixed random seed so the demo dashboard always shows the same
numbers (248 total, 42 new, 18 follow-ups due, 67 converted as specified). Every seeded record would
be flagged through the demo organization, so "clearly identified demo information" holds at the data
level, not only in the UI copy. None of this data exists in the current build.

`POST /api/v1/demo/reset` clears a demo organization's records atomically: leads (cascading notes
and follow-ups), activity, automation runs and notifications. It returns the deleted counts, keeps
the organization, users, automations and profile, and does **not** reseed. It returns 403 for any
non-demo organization. Seeding the sample dataset is Phase 10 work.

---

## 9. Data retention and privacy

| Data | Retention | Notes |
|---|---|---|
| Leads | Until soft-deleted; soft-deleted rows purged after 30 days by the scheduler purge job | Configurable via `LEAD_SOFT_DELETE_RETENTION_DAYS`; recovery window |
| Activities | 24 months | Configurable audit trail |
| Notifications | 12 months | Delivery evidence |
| Automation runs | 12 months | Debugging; only completed/skipped/failed runs are purged |
| AI suggestions | 12 months, or when the lead is purged | Cached output may contain lead content |
| Sessions | Deleted 30 days after expiry or revocation | No value in keeping |
| Password reset tokens | 7 days after expiry/use | Audit/debug window, then purged |
| Rate-limit events | 24 hours | Turns over constantly |
| Idempotency records | As soon as `expires_at` passes (default 24 h) | Prevents unbounded growth |

The scheduler runs `purge_expired_records` on every tick. `DATA_RETENTION_ENABLED=false` is an
explicit forensic hold and disables the whole job; individual windows are configurable. Export and
deletion requests are handled through the documented runbook in
`docs/PRIVACY_AND_DATA_REQUESTS.md`.

---

## 10. Acceptance criteria

- Every table and column matches the Phase 4 ORM models exactly (verified by comparing Alembic
  autogenerate output with no diff).
- All CHECK constraints exist in the migrated schema and are exercised by a test that attempts an
  invalid value.
- Every enum value used in `API_SPECIFICATION.md` and the frontend appears in §4.
- The cross-organization isolation test passes for every tenant table.
- `alembic upgrade head` on an empty SQLite file and on an empty PostgreSQL database both succeed.
