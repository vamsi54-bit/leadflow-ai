# Production Checklist — LeadFlow AI

Use this checklist before and after deploying the free-tier stack (Cloudflare Workers + Render Free +
Neon Free). Check items off only after observing the result. Never paste secrets into chat or commit
them. Stop if any provider requests payment details or starts a paid trial.

**Current phase status (2026-12-16):** production-hardening fixes are implemented and tested
locally; live deployment items remain unchecked because provider accounts/secrets are
owner-controlled and no real email was sent.

---

## A. Repository and secrets hygiene

- [ ] `git status --short` contains no `.env`, `.env.local`, dumps, keys or credentials
- [ ] `.env[.production]` files are ignored; only `*.example` templates are safe to track
- [ ] `render.yaml` has no secret values (only `sync: false` / `generateValue: true`)
- [ ] `.github/workflows/scheduler.yml` reads secrets only from GitHub repository secrets
- [ ] `frontend` has no backend secret (`GEMINI_API_KEY`, `JWT_SECRET_KEY`, DB URL, scheduler token)
- [ ] Dependency audits clean: backend `pip-audit`, frontend `npm audit`
- [ ] No `git push` or remote change without the owner's explicit authorization

## B. Neon Free PostgreSQL

- [ ] Free plan confirmed (no payment method, no trial, no auto-upgrade)
- [ ] Project/database created; pooled URL kept for Render, direct URL for migrations/dumps
- [ ] TLS enabled (`sslmode=require`) in the connection string
- [ ] `DATABASE_URL` stored only in the Render dashboard (or locally in an untracked env file)
- [ ] `alembic upgrade head` succeeds against Neon (or on first Render start) and
      `alembic current` reports `0004_phase11_safety (head)`
- [ ] `alembic check` reports `No new upgrade operations detected`
- [ ] Free-tier usage understood: 1 GB storage, 100 CU-hours/month, 5 GB egress, scale-to-zero
      after 5 min, PITR up to 6 hours limited to 1 GB change history, 1 manual snapshot, no
      scheduled backups

## C. Render Free API service

- [ ] Service type Web Service, runtime Python 3.12.10, plan **Free**, region chosen (Singapore in
      `render.yaml`)
- [ ] Root directory `backend`; build `pip install -r requirements.txt`
- [ ] Start command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
      (no `--forwarded-allow-ips="*"`; the app trusts only `TRUSTED_PROXY_HOPS`)
- [ ] Health check path `/health`; auto-deploy disabled if deploys should be manual
- [ ] `APP_ENV=production`, `DEBUG=false`, `LOG_LEVEL=INFO`
- [ ] `JWT_SECRET_KEY` random ≥32 chars, unique to production, not the placeholder
- [ ] `SCHEDULER_TRIGGER_TOKEN` random ≥32 chars, different from the JWT secret
- [ ] `FRONTEND_ORIGIN` is the exact `https://` Workers origin (comma-separated for extras)
- [ ] `TRUSTED_PROXY_HOPS=1` on Render
- [ ] `EXPOSE_API_DOCS=false` (default in production)
- [ ] `DATABASE_URL` points to Neon PostgreSQL (not SQLite, not Render Free Postgres)
- [ ] Pooled Neon host is used and prepared statements are disabled automatically (or
      `DB_DISABLE_PREPARED_STATEMENTS=true` for another pooler)
- [ ] `EMAIL_PROVIDER`, `BREVO_API_KEY` and `EMAIL_FROM` are either all set for real delivery or all
      blank for recorded-only mode
- [ ] `/health` returns `200` and `/health/ready` returns `{"status":"ok","database":"ok"}`
- [ ] `/api/docs`, `/api/redoc`, `/api/openapi.json` return `404`
- [ ] Logs show the redacted database URL only (no password/query string)

## D. Cloudflare Workers Free frontend

- [ ] Free plan confirmed; no custom domain or paid add-on purchased
- [ ] Repository connected (or `frontend/dist` deployed with `npx wrangler deploy`)
- [ ] Root directory `frontend`, build `npm ci && npm run build`, output `dist`
- [ ] Build env `VITE_API_BASE_URL=https://<service>.onrender.com` (no trailing slash/path)
- [ ] Build env `VITE_API_PREFIX=/api/v1`
- [ ] Build fails fast if `VITE_API_BASE_URL` is missing or non-HTTPS (local smoke test confirmed)
- [ ] `frontend/wrangler.jsonc` serves `dist` with `not_found_handling: single-page-application`
      and deep links load after refresh (no `_redirects` file required)
- [ ] `dist/_headers` applied: check CSP, HSTS, `X-Frame-Options`, `X-Content-Type-Options`
- [ ] Browser console has no errors; failed API calls show safe messages (including cold-start
      `502/503/504` friendly retry text and mode-aware timeout)

## E. Scheduler trigger (free external cron)

- [ ] `SCHEDULER_ENABLED=true` on Render; in-process loop preserved
- [ ] GitHub repository secrets `RENDER_BACKEND_URL` and `SCHEDULER_TRIGGER_TOKEN` set
- [ ] Manual **workflow_dispatch** succeeds with HTTP 200 and returns counters
- [ ] Missing token → `401`; wrong token → `401`; unconfigured → `404` (tested locally)
- [ ] Repeated call returns `selected=0` once queues drain (idempotent; tested locally)
- [ ] Owner understands best-effort limits: Render sleeps after 15 min, cold start ~1 min, GitHub
      cron minimum 5 min and can be delayed; no guaranteed timeliness on ₹0

## F. Production security verification (live)

- [ ] HTTPS works on both Workers and Render; HTTP redirects to HTTPS
- [ ] CORS allows only the configured Workers origin; unknown origin gets no
      `Access-Control-Allow-Origin`; no `Access-Control-Allow-Credentials`
- [ ] Security headers present on API and static responses
- [ ] `Cache-Control: no-store` on API responses
- [ ] Register/login/logout/refresh work from the hosted frontend
- [ ] Cross-workspace resource access returns `404`
- [ ] Public enquiry form works without auth and respects both the IP and email/phone limits
- [ ] Forged `X-Forwarded-For` values do not reset the public IP bucket
- [ ] Oversized JSON receives `413 payload_too_large`
- [ ] `Idempotency-Key` retry returns `Idempotent-Replay: true` and does not duplicate a lead
- [ ] Error responses expose no stack traces, SQL or internal paths
- [ ] Logs contain no passwords, tokens, reset links or full database URL

## G. Functional smoke (live)

- [ ] Create lead, add note, create/complete follow-up
- [ ] Notifications show `sent`/`failed` when Brevo is configured, or `logged`/`recorded_only` when
      it is blank; capped/suppressed runs show `suppressed`
- [ ] Password-reset request returns `202` for known and unknown emails, and a real email arrives
      only when Brevo is configured
- [ ] Dashboard and analytics numbers match created rows
- [ ] Refresh-token rotation invalidates the old token; logout revokes the session
- [ ] Public enquiry creates/merges a lead; a duplicate does not overwrite the stored message
- [ ] AI page honestly reports unavailable when `AI_ENABLED=false`

## H. Backup and recovery readiness

- [ ] Read `BACKUP_AND_RECOVERY.md`
- [ ] Export verified with `pg_dump` and restore tested on a temporary database (local drill passed;
      repeat against Neon before storing real data)
- [ ] Backup location is private, encrypted-at-rest, and outside the repository; no dumps in Git
- [ ] Owner knows Neon Free limits: PITR up to 6 hours (1 GB change history) and 1 manual snapshot;
      **no automated scheduled backups on Free**
- [ ] No automated backup claim is made unless actually configured and observed
- [ ] Tested restore procedure and rollback limits understood (Alembic downgrades can lose data)

## I. Cost and stop controls

- [ ] All three services show Free plan; no payment method required or added
- [ ] No paid domain, compute, database, storage, bandwidth add-on or paid trial active
- [ ] Provider notifications/usage alerts checked where available
- [ ] Monthly cost remains **₹0**; any upgrade requires explicit owner approval first

---

## Current verified status (local)

| Area | Status |
|---|---|
| Backend production config, CORS, security headers, API docs hidden, redacted logs | Tested (pytest) |
| Trusted-proxy IP handling, atomic public limits, body ceilings | Tested (pytest) |
| Email suppression, daily caps, Brevo error classification, reset delivery (mocked provider) | Tested (pytest) |
| Idempotency replay/conflict, retention purge | Tested (pytest) |
| Authenticated scheduler trigger | Tested (pytest + production PostgreSQL smoke) |
| PostgreSQL 17 migrations (`upgrade`, `check`, `downgrade base`, re-upgrade) | Tested on local Docker PostgreSQL |
| Production-mode API smoke on PostgreSQL (42 checks) | Tested |
| `pg_dump` / `pg_restore` into temporary database | Tested (row counts + Alembic head matched) |
| Frontend typecheck, unit tests, production build, `wrangler.jsonc`/`_headers` | Tested |
| Frontend production build rejects missing/non-HTTPS API URL | Tested |
| Live Cloudflare/Render/Neon deployment | **Not verified — owner accounts required** |
| Live email delivery through Brevo | **Not verified — no live key used** |
| Live GitHub Actions cron | **Not verified — remote repository required** |
