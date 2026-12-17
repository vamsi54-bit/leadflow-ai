# Setup Guide — LeadFlow AI

Everything you need to run this project on Windows. Written for a developer who is
learning, so each step says **where** to run it and **why** it exists.

Last verified: 2026-12-15 on Windows 11, Node 26.13.0, Python 3.12.10.

---

## 1. What is installed on this machine

| Tool | Version | Purpose |
|------|---------|---------|
| Node.js | v26.13.0 | Runs the frontend build tooling and dev server |
| npm | 11.20.0 | Installs JavaScript packages |
| Python | 3.12.10 | Runs the backend API |
| pip | 26.3 | Installs Python packages (inside the venv) |
| SQLite | 3.49.1 (bundled) | File-based database for development |
| Git | 2.55.0 | Version control |

Check them at any time:

```powershell
cd D:\LeadFlow-AI
node --version
npm --version
py -3.12 --version
git --version
```

---

## 2. Why Python 3.12 and not the default

The `py` launcher on this machine lists 3.10, 3.11, 3.12, 3.14 and 3.15, with **3.15 as the
default**. 3.15 is extremely new and some Python packages do not yet publish prebuilt Windows
wheels for it, which forces slow source builds and can fail outright.

3.12 has the widest wheel support for FastAPI, SQLAlchemy and Pydantic, so the project pins it.
Every command below uses `py -3.12` or the venv interpreter — never a bare `python`.

---

## 3. The virtual environment (venv)

A venv is a private folder of Python packages for this project only. Installing FastAPI here
does not affect the rest of your machine, and different projects can use different versions
without conflict.

It already exists at `backend\.venv`. To recreate it from scratch:

```powershell
cd D:\LeadFlow-AI
py -3.12 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install --upgrade pip
```

Activate it (optional — the full path `backend\.venv\Scripts\python.exe` always works):

```powershell
cd D:\LeadFlow-AI
backend\.venv\Scripts\Activate.ps1
```

If PowerShell refuses to run the script, it is the execution-policy default. Allow scripts
for the current user only:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

Leave the venv with:

```powershell
deactivate
```

Verify the interpreter version:

```powershell
backend\.venv\Scripts\python.exe --version
# Python 3.12.10
```

---

## 4. Frontend package management

`frontend\.npmrc` pins exact versions:

| Setting | Effect |
|---------|--------|
| `save-exact=true` | Installs are written as `1.2.3`, not `^1.2.3`, so a reinstall months later produces the same build |
| `fund=false` | Quieter install output |

React, Vite and Tailwind were installed in Phase 2 and are exact-pinned in
`frontend/package.json` and `package-lock.json`. Reinstall from `frontend\` with
`npm install`, then run `npm run dev`, `npm test` or `npm run build`.

---

## 5. Environment variables

Secrets and environment-specific settings never live in code. They live in `.env`, which Git
ignores.

```powershell
cd D:\LeadFlow-AI
Copy-Item .env.example .env
```

Then edit `.env`. Rules:

- `.env.example` is committed and contains **placeholders only**.
- `.env` holds real values and is **never** committed.
- Blank optional values disable that feature instead of crashing the app (email, AI).
- Production uses `.env.production.example` as a **placeholder template only**; real secrets live in
  the Render dashboard (or an untracked local file). Never paste secrets into chat.

Generate a strong JWT secret:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the output as `JWT_SECRET_KEY` in `.env`. Production also requires a **separate** random
`SCHEDULER_TRIGGER_TOKEN` (≥32 characters) and a PostgreSQL `DATABASE_URL`; `APP_ENV=production`
rejects SQLite, `DEBUG=true`, short/placeholder JWT or scheduler tokens, and non-HTTPS
`FRONTEND_ORIGIN`. `FRONTEND_ORIGIN` may be a comma-separated list of exact HTTPS origins;
wildcards, credentials, paths and empty entries are rejected. `/api/docs`, `/api/redoc` and
`/api/openapi.json` are hidden in production unless `EXPOSE_API_DOCS=true`.

AI is optional. To enable generation, add:

```
AI_ENABLED=true
AI_PROVIDER=gemini
GEMINI_API_KEY=<your-key>
GEMINI_MODEL=gemini-2.5-flash
```

Leave `AI_ENABLED=false` (or the key blank) to keep the honest unavailable state. `GEMINI_API_KEY`
is backend-only; never copy it into `frontend/.env.local` or any `VITE_*` variable.

### Frontend environment

The browser client reads its own Vite variables, which must be prefixed with `VITE_`:

```powershell
cd D:\LeadFlow-AI\frontend
Copy-Item .env.example .env.local
```

| Variable | Default | Purpose |
|---|---|---|
| `VITE_API_BASE_URL` | `http://localhost:8000` | FastAPI origin, no trailing slash or path. `npm run build` requires it and requires `https://` except for localhost/127.0.0.1/::1 (local smoke builds) |
| `VITE_API_PREFIX` | `/api/v1` | Version prefix appended by the client |

`frontend/.env.production.example` documents the production build values. On Cloudflare Workers set
`VITE_API_BASE_URL=https://<your-render-service>.onrender.com` in the project build environment.

There is no runtime mock switch. `vite.config.ts` aliases `@api-adapter` to the typed in-memory
adapter only when the mode is `test`; `npm run dev` and `npm run build` always use the HTTP client,
so sample fixtures are not in the production bundle. Never put secrets in `VITE_*` variables — they
are compiled into the bundle.

---

## 6. Database

Development uses SQLite: a single file, no server, nothing to install. The default URL is

```
DATABASE_URL=sqlite:///./data/leadflow.db
```

SQLite files are git-ignored because they are disposable local state. SQLite is for development and
tests only; `APP_ENV=production` rejects SQLite.

Production uses PostgreSQL through the same SQLAlchemy models and installs `psycopg[binary]`.
`postgresql://` URLs are normalised to `postgresql+psycopg://`; passwords and query strings are
redacted from logs. Only `DATABASE_URL` changes — the application code stays the same. Never upload
the local SQLite file to production.

Optional local PostgreSQL verification (Docker Desktop required; not needed for normal development):

```powershell
docker run --name leadflow-pg-local -e POSTGRES_USER=leadflow -e POSTGRES_PASSWORD=leadflow_local `
  -e POSTGRES_DB=leadflow_local -p 55432:5432 -d postgres:17-alpine
$env:DATABASE_URL="postgresql://leadflow:leadflow_local@127.0.0.1:55432/leadflow_local?sslmode=disable"
cd D:\LeadFlow-AI\backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\alembic.exe check
```

Run `tests/phase10_postgresql.py` only against a **throwaway** PostgreSQL database (it resets the
public schema); see the script docstring for the required environment variables.

Install the backend dependencies and create the schema:

```powershell
cd D:\LeadFlow-AI
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt

cd D:\LeadFlow-AI\backend
.\.venv\Scripts\alembic.exe upgrade head
```

The initial migration creates 13 tables. Run the API from `backend\`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Test and lint:

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\ruff.exe check .
```

Full backend documentation: `docs/BACKEND.md`.

---

## 7. Run commands from the right directory

| Task | Directory |
|------|-----------|
| Git commands | `D:\LeadFlow-AI` |
| Python / backend commands | `D:\LeadFlow-AI` (use `backend\.venv\Scripts\python.exe ...`) or `D:\LeadFlow-AI\backend` |
| npm commands | `D:\LeadFlow-AI\frontend` |

Most "command not found" and "no such file" errors are simply the wrong directory.

---

## 8. Verification checklist

Run after cloning or after any environment change:

```powershell
cd D:\LeadFlow-AI
node --version                                   # v26.x
npm --version                                    # 11.x
backend\.venv\Scripts\python.exe --version       # 3.12.x
backend\.venv\Scripts\python.exe -c "import sqlite3, ssl, venv; print('stdlib ok')"
git status --short                               # .venv / node_modules / .env absent
```

If every line passes, the environment is healthy.

---

## 9. Common problems

**`Activate.ps1 cannot be loaded because running scripts is disabled`**
Run `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`, then retry.

**`python` runs version 3.15 unexpectedly**
The `py` launcher default is 3.15. Use `py -3.12` explicitly.

**`npm install` is very slow**
First install downloads everything. Later installs use the local npm cache and are fast.

**Port already in use**
The frontend dev server uses 5173, the API will use 8000. Stop the other process or use
`npm run dev -- --port 5174`.

**Email and AI features are opt-in**
With no email provider configured, notifications are recorded as `status=logged`,
`provider=recorded_only`; nothing is transmitted. Set `EMAIL_PROVIDER=brevo`, `BREVO_API_KEY` and
`EMAIL_FROM` to send real email (suppression and daily caps still apply). AI is opt-in: set
`AI_ENABLED=true`, `AI_PROVIDER=gemini`, `GEMINI_API_KEY`, choose `GEMINI_MODEL` and restart the
backend. `/api/v1/ai/status` must report `enabled: true` before the Generate controls enable. If it
still reports disabled, read the `reason` it returns — a blank key, an unsupported provider or
`AI_ENABLED=false` are reported separately. A rejected key or unavailable model also reports
`503 ai_unavailable`; quota, timeout and malformed-output failures are distinct codes. Tests never
call Gemini and need no key.

---

## 10. Deployment preparation (Phase 10)

Phase 10 prepares the ₹0 free-tier production stack: Cloudflare Workers (frontend), Render Free web
service (backend) and Neon Free PostgreSQL (database). Provider accounts, secrets and live deploy
remain owner action; this repository has not been pushed or deployed.

- `docs/DEPLOYMENT.md` — exact provider setup steps, free-tier limits, env vars, scheduler trigger
  and current Prepared / Configured / Deployed / Tested / Not verified status.
- `docs/PRODUCTION_CHECKLIST.md` — pre/post-deploy checklist.
- `docs/BACKUP_AND_RECOVERY.md` — `pg_dump`/`pg_restore` runbook and Neon Free backup limits.
- `render.yaml`, `.env.production.example`, `frontend/.env.production.example`,
  `.github/workflows/scheduler.yml` — prepared deployment configuration.
- `tests/phase10_postgresql.py` — PostgreSQL migration and production API smoke script.

Never commit dumps, real env files or secrets. Frontend production builds fail fast without an
HTTPS `VITE_API_BASE_URL`.

---

## 11. Phase status

See `PROJECT_PROGRESS.md` for the current phase, what is complete and what is next.
