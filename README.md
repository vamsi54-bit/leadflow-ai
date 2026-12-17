# LeadFlow AI

Lead management and automation for coaching institutes and enquiry-driven businesses.

> **Every enquiry matters. Never lose a lead again.**

**Status:** Phase 10 complete (prepared and locally verified), with production-hardening fixes
applied. The React product UI talks to the FastAPI `/api/v1` backend with real authentication,
leads, notes, follow-ups, automations, notifications, dashboard, analytics, public enquiries and
demo clearing. Deployment for the ₹0 free-tier stack — Cloudflare Workers static assets, Render
Free Python web service and Neon Free PostgreSQL — is prepared and locally verified against
PostgreSQL 17; live provider deployment is **not deployed / not verified** because it requires the
owner's Cloudflare, Render and Neon accounts and secrets. Awaiting approval before any live deploy
or Phase 11.

Live behaviour worth knowing:

- Email delivery is provider-backed. With `EMAIL_PROVIDER=brevo`, `BREVO_API_KEY` and `EMAIL_FROM`
  set, acknowledgement/reminder/owner notifications are transmitted through Brevo. With no provider
  configured, notifications are recorded with `status=logged`, `provider=recorded_only` and
  `sent_at=null`; nothing is transmitted and the UI says so.
- Outbound email is gated by a suppression list plus per-recipient, per-workspace and global daily
  caps. Capped or suppressed runs are skipped and recorded as `suppressed`, not retried.
- AI is opt-in. Without `AI_ENABLED=true`, `AI_PROVIDER=gemini` and `GEMINI_API_KEY`, generation
  returns `503 ai_unavailable`; stored suggestions can still be reviewed. Nothing is ever sent or
  applied automatically.
- Password-reset links are sent through the same provider pipeline. In development the link is also
  written to the backend log. The API returns the same `202` whether or not the account exists.
- Starting without sample data is intentional; demo seeding is not implemented (`/demo/reset` only
  clears a demo workspace). No local development data is uploaded to production.
- Hosted builds require an explicit HTTPS `VITE_API_BASE_URL`; the frontend tolerates Render's
  ~1 minute free-tier cold start with a friendly retryable error and a 75 s timeout.
- Production requires PostgreSQL and a strong `SCHEDULER_TRIGGER_TOKEN`; an authenticated external
  scheduler trigger is available for free-tier cron (best effort, documented limits).
- `X-Forwarded-For` is only trusted up to `TRUSTED_PROXY_HOPS` (1 on Render), so a forged header
  cannot escape IP rate limits. Public forms also enforce an atomic email/phone identifier limit.
---

## What it does

- Captures enquiries from a public form and merges repeat enquiries
- Organises leads with status, priority, source, owner and search/filters
- Schedules, completes and tracks follow-ups with per-owner views
- Runs configurable automations and shows an honest delivery log
- Shows dashboard and analytics values computed from database rows
- Exposes an AI assistant for lead summaries, insights, follow-up drafts and next steps — each
  reviewed by a person

---

## Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React + TypeScript + Vite + Tailwind CSS |
| Routing / UI | React Router, Lucide, Recharts, React Hook Form, Zod |
| Backend | Python + FastAPI + Pydantic + SQLAlchemy |
| Database | SQLite (dev/test) ? PostgreSQL required for production |
| Deployment | Cloudflare Workers Free + Render Free + Neon Free (₹0 prepared) |
| Tests | Pytest, Vitest, React Testing Library |

---

## Repository layout

```
LeadFlow-AI/
  frontend/     React application (includes .env.example, .env.production.example)
  backend/      FastAPI application, Alembic migrations, tests and .venv
  docs/         Architecture, schema, API spec, backend guide, setup, QA, deployment,
                production checklist and backup/recovery
  tests/        Cross-cutting integration scripts (Phase 9 E2E, Phase 10 PostgreSQL)
  .env.example            Backend configuration template (development)
  .env.production.example Production backend template (placeholders only)
  render.yaml             Render Free web service Blueprint
  .github/workflows/      Prepared free external scheduler trigger
  PROJECT_PROGRESS.md     Live phase tracker
  MASTER_BUILD_PROMPT.md  The build specification
```

---

## Quick start

Requires Node.js 20.19+ and Python 3.12.

```powershell
cd D:\LeadFlow-AI
Copy-Item .env.example .env
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
```

Backend (creates the SQLite schema, then serves the API):

```powershell
cd D:\LeadFlow-AI\backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- Health: <http://localhost:8000/health>
- Database readiness: <http://localhost:8000/health/ready>
- Swagger: <http://localhost:8000/api/docs>
- API base: <http://localhost:8000/api/v1> (auth, organizations, leads, notes, activity, meta,
  follow-ups, automations, runs, notifications, dashboard, analytics, AI status, public forms, demo)

Lint and test backend:

```powershell
cd D:\LeadFlow-AI\backend
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\python.exe -m pytest -q
```

Frontend (a second terminal, with the backend running):

```powershell
cd D:\LeadFlow-AI\frontend
npm install
Copy-Item .env.example .env.local
npm run dev
```

- App: <http://localhost:5173>
- `VITE_API_BASE_URL` must point at the FastAPI origin (default `http://localhost:8000`).
- Development and production use the real HTTP adapter. Vitest swaps in a typed in-memory adapter
  via a Vite alias, so page tests need no server. That fixture module is not part of the production
  bundle.

Frontend checks:

```powershell
cd D:\LeadFlow-AI\frontend
npm run typecheck
npm test -- --run
npm run build
```

- Production builds enforce `VITE_API_BASE_URL` (HTTPS except localhost for local smoke tests).
- `frontend/wrangler.jsonc` serves `dist/` with Workers static assets and
  `not_found_handling: single-page-application`, so React Router deep links work without a
  `_redirects` file.

Full backend details: `docs/BACKEND.md`. Environment and tooling: `docs/SETUP.md`.
Phase 9 test results, defects fixed, and open limitations: `docs/QA_REPORT.md`.

---

## Deployment (₹0 free tier)

The target architecture is **Cloudflare Workers Free** (static Vite assets), **Render Free**
(FastAPI web service, `0.0.0.0:$PORT`, `/health` check, migrations on start) and **Neon Free
PostgreSQL** (persistent database; Render's free Postgres expires after 30 days and is not used).

| Provider | Plan | Monthly cost |
|---|---|---|
| Cloudflare Workers | Free | ₹0 |
| Render Web Service | Free | ₹0 |
| Neon PostgreSQL | Free | ₹0 |

Start here:

- `docs/DEPLOYMENT.md` — architecture, verified free-tier limits, manual provider steps, env vars,
  security config, scheduler reliability and status.
- `docs/PRODUCTION_CHECKLIST.md` — pre/post-deploy checklist with current verified status.
- `docs/BACKUP_AND_RECOVERY.md` — `pg_dump`/`pg_restore` procedure, Neon Free PITR/snapshot limits
  and tested rollback constraints.

Never paste API keys, passwords or signing secrets into chat or commit them. Provider accounts,
secrets and deployment remain the owner's action; no Git push or deployment was performed.
