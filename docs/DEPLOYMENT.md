# Deployment Guide — LeadFlow AI (₹0 Free Tier)

**Status:** Phase 10 preparation is **complete and locally verified**. Live provider deployment is
**not deployed / not verified** because it requires the owner's Cloudflare, Render and Neon accounts
and secrets. Do not paste API keys, passwords or signing secrets into chat.

**Last updated:** 2026-12-15

---

## 1. Target architecture (₹0)

```text
Browser
  │  HTTPS
  ▼
Cloudflare Workers (static Vite assets, free)
  │  HTTPS JSON + Bearer token (CORS: exact Workers origin only)
  ▼
Render Free Web Service (FastAPI + in-process scheduler, free)
  │  TLS PostgreSQL connection (psycopg 3)
  ▼
Neon Free PostgreSQL (persistent database, free)

GitHub Actions (free for public repos)
  │  scheduled POST /api/v1/internal/scheduler/tick
  └─ X-Scheduler-Token header (wakes Render and runs one idempotent tick)
```

No paid domains, databases, storage, workers, compute or billing details are required.

---

## 2. Cost table and verified free-tier limits

Re-check provider pricing before creating resources; free tiers can change.

| Provider | Service | Plan | Monthly cost | Verified free-tier limits (2026-12-15) |
|---|---|---|---|---|
| Cloudflare | Workers static assets (frontend) | Free | **₹0** | 100,000 requests/day; static asset requests free and unmetered; 20,000 files/version; 25 MiB max single asset; Workers Builds available on the free plan; custom domains supported |
| Render | Web Service (Python API) | Free | **₹0** | Spins down after 15 min without inbound traffic; cold start ≈1 min; ephemeral filesystem; 750 instance hours per workspace per calendar month; monthly outbound bandwidth and build-pipeline allowances; free PostgreSQL is **not used** (expires after 30 days, no backups) |
| Neon | PostgreSQL | Free | **₹0** | 100 projects; 10 branches/project; 100 CU-hours/project/month; up to 2 CU compute; scale-to-zero after 5 min inactivity; 1 GB storage/project (up to 20 GB total); 5 GB egress/project/month; instant restore/PITR up to 6 hours limited to 1 GB change history/project; 1 manual snapshot; **no scheduled backups** |
| GitHub | Actions (external cron trigger) | Free for public repositories | **₹0** | Standard GitHub-hosted runners free in public repos; cron minimum interval 5 minutes and runs are best effort (can be delayed) |

**Total fixed monthly cost: ₹0.** No auto-upgrades, paid trials, paid databases, paid storage or
payment details are configured. If a provider asks for a payment method or starts a trial, stop.

---

## 3. Files prepared for deployment

| File | Purpose |
|---|---|
| `render.yaml` | Render Blueprint for a Free Python web service: `rootDir: backend`, build `pip install -r requirements.txt`, start `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/health`, `autoDeployTrigger: off`, generated JWT/scheduler secrets, production env defaults. Uvicorn does **not** trust forwarded headers; the app resolves the client IP from `TRUSTED_PROXY_HOPS` |
| `frontend/wrangler.jsonc` | Workers static-assets config: `assets.directory: ./dist`, `not_found_handling: single-page-application` for React Router deep links |
| `frontend/public/_headers` | Workers static-asset security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `COOP`, HSTS, CSP) and immutable cache for `/assets/*` |
| `.github/workflows/scheduler.yml` | Prepared 5-minute GitHub Actions cron calling the authenticated scheduler trigger with repository secrets |
| `.env.production.example` | Production backend environment template — placeholders only |
| `frontend/.env.production.example` | Production frontend build variable template — placeholders only |
| `tests/phase10_postgresql.py` | PostgreSQL migration, production API smoke and scheduler-trigger verification script (local/CI) |

No secrets are stored in these files. `.env` and `.env.*` remain git-ignored except the two safe
`*.example` templates.

---

## 4. Manual deployment steps (owner action required)

> These steps have **not** been performed. Do them only when you are ready. Never paste real
> secrets into chat, tickets or commits — enter them directly in the provider dashboards.

### Step 1 — Neon Free PostgreSQL

1. Create a Neon account and a project in the region closest to your users (for example Singapore
   or Mumbai/Singapore depending on Neon availability).
2. Create the database (default `neondb` is fine, or create `leadflow`).
3. Copy the **pooled** connection string (host ends in `-pooler`) for the Render app and keep the
   **direct** connection string for migrations and `pg_dump` if Neon provides both. Use TLS:
   append `?sslmode=require` if it is not already present.
4. The app accepts `postgresql://...` and normalises it to the installed `psycopg` 3 driver
   (`postgresql+psycopg://...`). No password or connection string is committed or logged in full.

### Step 2 — Render Free Web Service

Option A — Blueprint (recommended): push this repository to your own GitHub/GitLab repository
(only with your explicit authorization), then in Render choose **New → Blueprint** and select the
repository. Render reads `render.yaml`. When prompted for `sync: false` values enter:

- `DATABASE_URL` = Neon **pooled** PostgreSQL URL
- `FRONTEND_ORIGIN` = your Cloudflare Workers HTTPS origin (for example
  `https://leadflow-ai.<your-subdomain>.workers.dev`; comma-separated if you add a custom domain)

`JWT_SECRET_KEY` and `SCHEDULER_TRIGGER_TOKEN` are generated by Render (`generateValue: true`).
Copy the generated `SCHEDULER_TRIGGER_TOKEN` value into the GitHub Actions repository secret of
the same name (GitHub repo **Settings → Secrets and variables → Actions**).

Option B — Manual Web Service in the Render Dashboard:

- Type: Web Service, runtime Python 3.12.10, region Singapore, **plan Free**
- Root directory: `backend`
- Build command: `pip install -r requirements.txt`
- Start command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check path: `/health`
- Environment variables: copy the keys from `.env.production.example` / `render.yaml`; set the
  database URL, Workers origin and optional Brevo values from your dashboards; generate random
  `JWT_SECRET_KEY` and `SCHEDULER_TRIGGER_TOKEN` separately with
  `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- Keep **Auto-Deploy off** if you want deploys to be deliberate.

After the first deploy, verify:

- `https://<your-service>.onrender.com/health` returns `{"status":"ok",...}`
- `https://<your-service>.onrender.com/health/ready` returns `{"status":"ok","database":"ok"}`
- `/api/docs` and `/api/openapi.json` return `404` (hidden in production by default)

### Step 3 — Cloudflare Workers (Free)

1. Create a Cloudflare account and choose **Workers & Pages → Create → Workers → Connect to Git**
   (or deploy from the CLI with `npx wrangler deploy` after `npm run build`).
2. Build settings / local build:
   - Root directory: `frontend`
   - Build command: `npm ci && npm run build`
   - Build output directory: `dist` (already declared in `frontend/wrangler.jsonc`)
   - Deploy command: `npx wrangler deploy`
3. Environment variable (Production and Preview as needed):
   - `VITE_API_BASE_URL=https://<your-service>.onrender.com` — HTTPS origin only, no path or
     trailing slash. Production builds fail fast if it is missing or non-HTTPS (except localhost
     for local smoke tests).
   - `VITE_API_PREFIX=/api/v1`
4. `frontend/wrangler.jsonc` declares `assets.directory: ./dist` and
   `not_found_handling: single-page-application`, so React Router deep links are served without a
   `_redirects` file. `frontend/public/_headers` is copied into `dist/` and applies the Workers
   static-asset security headers.
5. Copy the resulting Workers origin (for example
   `https://leadflow-ai.<your-subdomain>.workers.dev`) into Render's `FRONTEND_ORIGIN` and redeploy
   if it changed. Exact origins only; wildcards and credentials are rejected by the backend.

### Step 4 — External scheduler trigger (free, optional but recommended)

1. In the GitHub repository that hosts the code and has Actions enabled, add repository secrets:
   - `RENDER_BACKEND_URL` = `https://<your-service>.onrender.com` (no trailing slash)
   - `SCHEDULER_TRIGGER_TOKEN` = the exact token configured on Render
2. `.github/workflows/scheduler.yml` runs every 5 minutes and on manual dispatch. It calls
   `POST /api/v1/internal/scheduler/tick` with the token, retrying transient cold-start failures.
3. The endpoint is authenticated and idempotent; it is disabled (404) if the token is unset and
   returns 401 for a missing/wrong token. Never call it without the token and never expose the
   token to the browser.

### Step 5 — Live verification

Run the checks in `PRODUCTION_CHECKLIST.md` against the deployed URLs, including:

- Frontend loads over HTTPS, deep links work, browser console has no errors
- Register/login works from the Workers origin (CORS preflight succeeds)
- Security headers are present on both Cloudflare and Render responses
- Create a lead, note, follow-up and public enquiry; check dashboard values
- Scheduler trigger invoked manually from GitHub Actions and returns 200
- Logs do not contain database passwords, JWTs, reset tokens or scheduler tokens

---

## 5. Production environment variables

Backend (set in Render; see `.env.production.example` for full template):

| Variable | Production value |
|---|---|
| `APP_ENV` | `production` |
| `DEBUG` | `false` |
| `LOG_LEVEL` | `INFO` |
| `PYTHON_VERSION` | `3.12.10` |
| `DATABASE_URL` | Neon PostgreSQL URL (pooled for app; TLS) |
| `JWT_SECRET_KEY` | Random ≥32 chars, generated per environment |
| `SCHEDULER_TRIGGER_TOKEN` | Separate random ≥32 chars |
| `FRONTEND_ORIGIN` | Exact `https://<worker>.<subdomain>.workers.dev` (comma-separated allowed) |
| `TRUSTED_PROXY_HOPS` | `1` on Render (Render appends the observed peer to `X-Forwarded-For`) |
| `DB_DISABLE_PREPARED_STATEMENTS` | `false`; auto-enabled for a Neon `-pooler` host |
| `EMAIL_PROVIDER` | Blank for recorded-only, or `brevo` with `BREVO_API_KEY` + `EMAIL_FROM` |
| `EMAIL_RATE_LIMIT_PER_RECIPIENT_PER_DAY` | `5` |
| `EMAIL_RATE_LIMIT_PER_WORKSPACE_PER_DAY` | `200` |
| `EMAIL_RATE_LIMIT_GLOBAL_PER_DAY` | `300` |
| `DATA_RETENTION_ENABLED` | `true` |
| `IDEMPOTENCY_TTL_HOURS` | `24` |
| `EXPOSE_API_DOCS` | `false` (or omit) |
| `SCHEDULER_ENABLED` | `true` (in-process loop; may sleep with the free service) |
| `SCHEDULER_POLL_SECONDS` | `60` |
| `AI_ENABLED` | `false` unless you add a Gemini key later |
| `AI_RATE_LIMIT_PER_USER_PER_HOUR` | `10` |
| `AI_RATE_LIMIT_PER_WORKSPACE_PER_DAY` | `30` |
| `AI_RATE_LIMIT_GLOBAL_PER_DAY` | `100` |
| `GEMINI_API_KEY` | Blank / server-side only; never in `VITE_*` |

Frontend (Cloudflare Workers build environment):

| Variable | Production value |
|---|---|
| `VITE_API_BASE_URL` | `https://<your-service>.onrender.com` |
| `VITE_API_PREFIX` | `/api/v1` |

Production startup **fails fast** if: `DEBUG=true`; JWT secret is short/placeholder; database is
SQLite instead of PostgreSQL; any `FRONTEND_ORIGIN` is non-HTTPS; or the scheduler token is
missing/short. Wildcard, credentialed, empty, or path-bearing origins are always rejected.

---

## 6. Security configuration in production

- HTTPS everywhere: Cloudflare Workers and Render provide TLS; HSTS is emitted by the backend in
  production and by Workers `_headers`.
- Backend responses set `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`,
  `Cross-Origin-Opener-Policy`, and `Cache-Control: no-store` for `/api/*`.
- CORS uses exact configured origins only and never allows credentials.
- Swagger/ReDoc/OpenAPI are disabled by default in production (`EXPOSE_API_DOCS=false`).
- Secrets are never logged; database URLs are logged redacted (password and query hidden).
- Rate limits, Argon2id password hashing, refresh-token rotation with reuse detection, tenant
  scoping and public-enquiry honeypot/limits are preserved. Public-form IP and email/phone buckets
  are consumed atomically, and forged `X-Forwarded-For` values are ignored unless within
  `TRUSTED_PROXY_HOPS`.
- Outbound email checks a persisted suppression list and per-recipient/workspace/global daily caps.
  A public duplicate can no longer overwrite stored lead fields.
- JSON bodies are capped at 64 KiB (16 KiB on the public form); oversized bodies receive
  `413 payload_too_large` before parsing.
- `POST /leads` and public enquiries support `Idempotency-Key` replay; a replayed key returns the
  stored response instead of creating a duplicate row.
- Error envelopes are safe: no stack traces, SQL or internal paths.
- CSP in `_headers` allows `connect-src 'self' https:` because the API origin is configured at
  build/deploy time rather than in static headers; tighten it to the exact Render origin if you
  prefer a stricter policy.

---

## 7. Scheduler reliability on free hosts

The existing in-process scheduler is preserved and still runs every 60 seconds while the Render
service is awake. **Known limit:** Render Free spins down after 15 minutes without inbound traffic;
while asleep, in-process ticks cannot run on time. The prepared GitHub Actions 5-minute trigger
wakes the service and runs the same atomic tick. GitHub cron is best effort (runs may be delayed,
and a cold start takes up to about a minute), so follow-up/inactivity automation is **near-real-time,
not guaranteed**. The trigger is token-authenticated, returns 404 when unconfigured, 401 on a wrong
or missing token, and is idempotent (conditional claims + unique idempotency keys), so delayed or
repeated calls cannot double-execute runs. If guaranteed timeliness is required, a paid always-on
worker or external scheduler would be needed — out of scope for ₹0.

---

## 8. Rollback and limitations

- **Code rollback:** redeploy the previous Git commit in Render and Cloudflare Workers (or upload the
  previous `dist`). `autoDeployTrigger: off` keeps deploys deliberate.
- **Database rollback:** Alembic downgrades exist for all migrations, but they drop columns/
  tables and lose data. Prefer restoring a verified `pg_dump`/snapshot into a new database; see
  `BACKUP_AND_RECOVERY.md`. Never downgrade production without a fresh backup and explicit
  approval.
- **Free-tier limits:** Render cold starts (~1 min) and 750 instance-hours/month; Neon compute
  scale-to-zero, 1 GB storage and 5 GB egress; Cloudflare Workers free request/build limits; GitHub
  Actions cron delay and public-repo requirement for free minutes. Exceeding any limit can suspend
  service or require payment — stop rather than upgrade without approval.
- **Email delivery is opt-in.** With no provider it remains `status=logged` and nothing is
  transmitted. With Brevo configured, delivery is real but still subject to suppression and daily
  caps; a real Brevo send was not exercised in this environment. Password reset uses the same
  pipeline and returns the same response for unknown accounts. AI remains off by default; no live
  Gemini key was tested.
- **No dev data was uploaded** and no SQLite→PostgreSQL data migration is included. Any real data
  migration needs a backup, documented plan and explicit user approval.
- **Demo seeding is not implemented**; `/demo/reset` clears a demo workspace without reseeding.
- **Single process:** free deployment runs one Uvicorn worker so the in-process scheduler is
  single-instance.
- **Tenant isolation and retention:** every query remains workspace-scoped; the scheduler's purge
  job only deletes rows past the configured windows and can be disabled with
  `DATA_RETENTION_ENABLED=false`.

---

## 9. Deployment status

| Item | Status |
|---|---|
| Free-tier architecture, limits and runbooks | **Prepared** |
| `render.yaml`, Workers `wrangler.jsonc`/`_headers`, workflow, env templates | **Prepared / Configured** |
| Production hardening (trusted-proxy IPs, atomic public limits, email suppression/caps, reset delivery, idempotency, retention, body ceilings, Neon pooled mode) | **Implemented and tested locally** |
| PostgreSQL migrations and API smoke on local Docker PostgreSQL 17 | **Tested** (42 checks) |
| Backup `pg_dump`/`pg_restore` drill on local PostgreSQL | **Tested** (row counts and Alembic head matched) |
| Frontend production build with `wrangler.jsonc`/`_headers` | **Tested locally** |
| Cloudflare Workers deployment | **Not deployed / Not verified** |
| Render deployment | **Not deployed / Not verified** |
| Neon database creation and production data | **Not created / Not verified** |
| GitHub Actions scheduler trigger on a remote repo | **Prepared, not running / Not verified** |
| Live browser verification against hosted URLs | **Not performed** |

See `PROJECT_PROGRESS.md` Phase 10 for the full verification record and remaining manual steps.
