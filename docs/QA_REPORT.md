# LeadFlow AI — Phase 9 QA Report

**Date:** 2026-12-15
**Phase:** 9 — Testing & QA
**Verdict:** **PASS with documented limitations.** All automated suites are green, the live
end-to-end flow passes, and the responsive, accessibility and security checks are complete. The
defects found during this pass were six small frontend accessibility/meta issues, one fragile
test assertion and one documentation drift; all eight were fixed and the suites were re-run
afterwards. No backend product defect was found. The items in
[Known issues](#13-known-issues-not-fixed) and [Not verified](#14-not-verified) are real gaps,
not passes.

---

## 1. Scope and method

This pass exercised the product exactly as built in Phases 0–8, without redesign or scope
expansion:

1. Backend regression suite, coverage, lint and migration drift.
2. Frontend unit suite, TypeScript check and production build.
3. API contract check between `docs/API_SPECIFICATION.md` and the generated OpenAPI schema.
4. A live end-to-end run against a real Uvicorn server and an isolated SQLite database (no mocks).
5. Browser end-to-end flows through the real UI against the real backend.
6. Failure injection: database down, AI credentials absent, invalid/expired credentials,
   cross-workspace resource access, duplicate resources and rate limits.
7. Responsive layout checks at 360/768/1024/1280/1536 px.
8. Accessibility checks (Lighthouse + keyboard/skip-link checks).
9. Security checks: tenant isolation, CORS, secret scan, dependency audits, bundle scan.
10. Analytics endpoint checks: response shape and seeded counts against an isolated workspace.

**No live Gemini request was made.** No Gemini key exists in this environment, so provider
behaviour is verified only through the injected fake provider/transport in the automated tests.

---

## 2. Environment under test

| Component | Version / detail |
|---|---|
| OS | Windows (win32), repository at `D:\LeadFlow-AI` |
| Node.js / npm | v26.13.0 / 11.20.0 |
| Frontend | React + Vite 8.4.1, TypeScript, Vitest 5.1.2 |
| Python | 3.12.10 (`backend/.venv`) |
| Backend | FastAPI 0.166.0, Pydantic 2.14.4, SQLAlchemy, Alembic |
| Database | SQLite (file per run); migration head `0003` |
| Backend server | Uvicorn on `127.0.0.1:8033` with an isolated QA database |
| Frontend server | Vite dev server on `127.0.0.1:5179`, `VITE_API_BASE_URL=http://127.0.0.1:8033` |
| Browser | In-app Chromium browser (OpenCode browser tools), logged-in QA workspace |
| Live E2E DB | Fresh SQLite migrated to head inside the OS temp directory |
| External calls | None (AI disabled; automation notifications are log-only) |

QA-only additions to the backend virtual environment: `coverage==7.18.0` and `pip-audit==2.10.1`.
They are **not** application dependencies and are not imported by the app.

---

## 3. Results at a glance

| # | Check | Command / method | Result |
|---|---|---|---|
| 1 | Backend lint | `ruff check app tests` | **Pass** — all checks passed |
| 2 | Backend tests | `python -m pytest -q` | **268 passed** (1 third-party deprecation warning) |
| 3 | Backend coverage | `coverage run --source=app -m pytest -q` | **94%** statements (4,467 stmts, 255 missed) |
| 4 | Migration drift | `alembic check` | **Pass** — no new upgrade operations |
| 5 | API contract | `pytest tests/test_api_contract.py` | **6 passed** — 50 paths / 61 operations match docs |
| 6 | Frontend typecheck | `npm run typecheck` | **Pass** |
| 7 | Frontend tests | `npm test -- --run` | **62 passed** in 12 files |
| 8 | Frontend build | `npm run build` | **Pass** (1 MB chunk warning, pre-existing) |
| 9 | Live API E2E | `backend/.venv/Scripts/python.exe tests/phase9_e2e.py` | **74 checks passed** in 21.7 s |
| 10 | Browser E2E | Real UI, all routes | **Pass**, zero console errors |
| 11 | Responsive 360–1536 | Iframe harness, 10 routes × 5 widths | **50/50 no horizontal overflow** |
| 12 | Accessibility | Lighthouse on 10 page types | **1.00** accessibility on all re-measured pages |
| 13 | Dependency audit | `pip-audit`, `npm audit` (prod + full) | **0 known vulnerabilities** |
| 14 | Secret scan | Regex scan of repo + frontend build | **No key-shaped secrets found** |
| 15 | Tenant isolation | Live E2E cross-workspace probes | **All 5 probes returned 404** |

---

## 4. Backend regression

```
$ ruff check app tests
All checks passed!

$ python -m pytest -q
268 passed, 1 warning in 186.17s
```

The single warning is a third-party `StarletteDeprecationWarning` about `httpx` in
`starlette.testclient`; it predates this phase and is not raised by project code.

### 4.1 Collected tests by file (268 total)

| Tests | File |
|---:|---|
| 44 | `tests/test_ai_provider.py` |
| 26 | `tests/test_schemas.py` |
| 23 | `tests/test_auth_api.py` |
| 19 | `tests/test_config.py` |
| 18 | `tests/test_leads_api.py` |
| 17 | `tests/test_app.py` |
| 16 | `tests/test_automations_api.py` |
| 16 | `tests/test_models.py` |
| 12 | `tests/test_automation_engine.py` |
| 11 | `tests/test_follow_ups_api.py` |
| 10 | `tests/test_database.py` |
| 9 | `tests/test_scheduler.py` |
| 7 | `tests/test_organizations_api.py` |
| 7 | `tests/test_public_api.py` |
| 7 | `tests/test_rate_limit.py` |
| 7 | `tests/test_security.py` |
| 6 | `tests/test_ai_demo_api.py` |
| 6 | `tests/test_api_contract.py` |
| 5 | `tests/test_dashboard_analytics_api.py` |
| 2 | `tests/test_migrations.py` |

### 4.2 Coverage (94% total)

| Module | Coverage | Notable uncovered branches |
|---|---:|---|
| `app/ai/gemini.py` | 79% | Real HTTP transport error paths (network, non-JSON bodies) |
| `app/database/initialization.py` | 69% | Bootstrap/seed helper paths |
| `app/services/timeframes.py` | 74% | Unusual timeframe bounds |
| `app/database/types.py` | 85% | SQLite/Postgres type decorators |
| `app/automation/engine.py` | 86% | Rare provider/condition branches |
| `app/automation/scheduler.py` | 87% | Scheduler loop error recovery |
| `app/services/ai.py` | 89% | Provider failure branches |
| `app/services/analytics.py` | 90% | Empty/sparse bucket edges |
| `app/services/follow_ups.py`, `app/services/leads.py` | 91% | Rare filter/sort combinations |
| `app/services/auth.py` | 92% | Expired-token edge paths |
| All API route modules | 96–100% | `notes.py` 98%, `ai.py` 96%, the rest 100% |

Coverage was not previously measured, so 94% is a new baseline rather than a regression.

### 4.3 API contract check (new in Phase 9)

`tests/test_api_contract.py` parses every operation written in **bold** in
`docs/API_SPECIFICATION.md` and compares it with the FastAPI-generated OpenAPI schema:
**50 paths and 61 operations match exactly**, including trailing-slash aliases. Writing the test
exposed stale documentation, which was corrected (documentation only — no API behaviour changed):

- added the missing `GET /meta/owners`, `GET /automations/{id}` and `GET /follow-ups/{id}` entries;
- documented the note alias paths;
- marked the health endpoints in the same bold convention as everything else.

### 4.4 Migrations

`alembic check` reports `No new upgrade operations detected.` The migration head is
`0003_phase8_ai_kinds`; the fresh E2E database was migrated from scratch to head during the run
(output starts with `migrate head`).

---

## 5. Frontend verification

```
$ npm run typecheck      → pass (tsc --noEmit)
$ npm test -- --run      → 12 files, 62 tests passed
$ npm run build          → pass; 2890 modules transformed in 2.21 s
```

Build output: `dist/assets/index-*.js` 1,019.69 kB (289.71 kB gzip) and
`dist/assets/index-*.css` 47.42 kB (9.36 kB gzip). Vite warns that the JS chunk exceeds 500 kB;
this is the pre-existing single-chunk structure, not a new regression. `robots.txt` is copied into
`dist/` and served.

Test files (12): `AppShell`, `Dialog`, `Button`, `Badge`, `Table`, `Input`, `Toast`,
`SuggestionCard`, `auth-pages`, `pages`, `services/mock`, `services/real`.

### 5.1 Test defect found and fixed

`src/pages/pages.test.tsx › creates a lead from the dialog and shows it in the list` failed in a
full-suite run with `Found multiple elements with the text: Test Applicant`. The lead list renders
a desktop table **and** a mobile card list (both present in the DOM, toggled by CSS), so the
single-match assertion was fragile — the product behaviour is correct. The assertion now uses
`findAllByText(...)` and checks a non-empty result. This was a test defect, not a product defect.
After the fix the suite passed three consecutive full runs.

---

## 6. Live API end-to-end (real server, isolated database)

Script: `tests/phase9_e2e.py` (run from the repository root with the backend virtual environment).
It starts a real Uvicorn process on `127.0.0.1:8031` with a fresh migrated SQLite file, exercises
the HTTP API, and shuts the server down.

**Result: 74/74 checks passed in 21.7 s**, no external network calls, AI disabled.

| Group | Checks | What was proven |
|---|---:|---|
| Startup and health | 4 | migration to head, `/health` 200, request-id header, `/ready` 200 |
| Auth | 10 | register 201, duplicate 409, wrong password 401, login, `/me`, rotating refresh pairs, refresh reuse detection |
| Leads | 6 | create, owner resolution, duplicate 409, search/filter/sort, detail counts, status transition + illegal transition 409 |
| Notes and activity | 4 | create/list/update, alias update, activity feed includes transitions and notes |
| Follow-ups | 6 | create, duplicate pending 409, bucket counts, read-one, complete 204, double-complete 409 |
| Automations and scheduler | 6 | five defaults provisioned, toggle, read-one, lead-created runs execute, notification rows written, delivery log-only |
| Dashboard | 5 | summary, trends, sources, upcoming follow-ups, recent activity |
| Analytics | 4 | overview numbers derived from data, time series, breakdown, follow-up buckets |
| Public enquiry | 4 | form lookup, enquiry saved, duplicate merge, lead visible in workspace |
| AI without credentials | 6 | honest status, all four generation endpoints `503 ai_unavailable`, zero suggestion rows |
| Errors and isolation | 12 | 404, 422, 401 (no/garbage token), second workspace, five cross-workspace 404s, demo reset scoping, logout revocation |
| Failure injection | 2 | database-down server fails fast and logs honestly |

<details>
<summary>Full list of the 74 passed checks</summary>

```
migrate head
health 200
request id header
readiness 200
register 201
duplicate registration 409
wrong password 401 invalid_credentials
login 200
me 200
refresh rotation 200
refresh returns new tokens
second family rotates
old refresh token rejected as reuse
create lead 201
lead owner resolved
duplicate lead 409
search/filter/sort leads
lead detail with counts
lead status transition
illegal status transition 409
create note 201
list notes
update note
alias note update
activity includes transitions and notes
create follow-up 201
duplicate pending follow-up 409
follow-up bucket count
read one follow-up
complete follow-up 204
complete twice 409
five automations provisioned
automation toggle
read one automation
lead-created runs execute
notification records written
delivery stays log-only
dashboard summary
dashboard trends
dashboard sources
dashboard upcoming
dashboard recent activity
analytics overview derived numbers
analytics timeseries
analytics breakdown
analytics follow-ups
public form lookup
public enquiry saved
public enquiry duplicate merge
public enquiry visible in workspace
ai status honest
ai summary unavailable
ai insights unavailable
ai reply-draft unavailable
ai next-step unavailable
ai writes nothing when disabled
unknown lead 404
malformed id 422
unauthenticated 401
garbage token 401
second workspace 201
cross-workspace get /leads/{id} is 404
cross-workspace patch /leads/{id} is 404
cross-workspace get /leads/{id}/notes is 404
cross-workspace get /follow-ups/{id} is 404
cross-workspace post /ai/leads/{id}/summary is 404
demo reset scoped to demo org
demo reset clears workspace
workspace empty after reset
logout 204
access token revoked
db-down server fails fast
db-down failure is logged honestly
ai_suggestions empty after QA
```

</details>

---

## 7. Failure injection

| Scenario | Injection | Expected | Observed | Verdict |
|---|---|---|---|---|
| Database unavailable at boot | E2E starts Uvicorn with an unusable database URL | Refuse to serve | Process exits non-zero, log line recorded, no healthy port | **Pass (fail-fast)** |
| Database fails at runtime | Unit test only (`tests/test_app.py`) | `/ready` → 503 | 503 response asserted | **Pass (unit only — see limitations)** |
| AI not configured | No key, `AI_ENABLED` unset | Status disabled; generation 503; no writes | All four endpoints `503 ai_unavailable`; zero suggestion rows | **Pass** |
| Refresh-token reuse | Reuse an already-rotated refresh token | Reject and revoke family | Old token rejected as reuse | **Pass** |
| Duplicate lead | Same identity twice | 409 | 409 | **Pass** |
| Duplicate pending follow-up | Two pending follow-ups for one lead | 409 | 409 | **Pass** |
| Illegal status transition | Completed/terminal transition | 409 | 409 | **Pass** |
| Cross-workspace read/write | Second workspace token on first workspace IDs | 404 (not 403, no existence leak) | 404 on 5 resource types | **Pass** |
| Malformed UUID | Non-UUID path segment | 422 | 422 | **Pass** |
| Missing/garbage token | No `Authorization`; junk bearer | 401 | 401 | **Pass** |
| Enquiry rate limit | Burst of public submissions | 429 after limit | 5th probe in the burst returned 429 (one earlier UI submission already counted; limit is 5/hour) | **Pass** |
| Duplicate enquiry | Same contact twice | Merge into existing lead | Merge confirmed; no duplicate lead | **Pass** |
| Unknown lead | Random UUID | 404 | 404 | **Pass** |

The database-down test proves the server **does not start** when the database is unavailable at
startup (the lifespan readiness check raises). It does **not** prove graceful runtime degradation;
the 503 `not_ready` path is covered only by a unit test. That distinction is recorded rather than
blurred.

---

## 8. Browser end-to-end (real UI)

The in-app Chromium browser was driven against the Vite app and the QA backend.

| Flow | Result |
|---|---|
| Register a workspace (`Browser Academy`, `qa-browser@example.com`) | Pass |
| Create lead "Aarav Browser" via the dialog | Pass |
| Add a note, change status New → Contacted | Pass |
| Schedule a follow-up, verify it on the dashboard | Pass |
| Visit dashboard, leads, lead detail, follow-ups, automation, analytics, AI, settings | All rendered with real data |
| Public enquiry form submitted as "Meera Public" | Pass — reference `LF-ZBNM4T`, lead visible in the workspace list |
| AI page with no key | Shows unavailable state, no fake results |
| Automation page | Explains log-only delivery |
| Unknown app route, unknown public route, invalid enquiry key | Friendly 404 / unavailable pages |
| Console errors during the flows | **Zero** across all visited pages |

Keyboard checks: the skip link is the first tab stop; activating it moved focus to `<main>` (this
was broken before the Phase 9 fix, see §11); the account menu opens with `Enter`, `ArrowDown`
moves to the first item, `Escape` closes it and returns focus to the trigger; the mobile drawer
opens at 360 px, exposes the seven navigation links, locks body scroll and closes via its button.

---

## 9. Responsive verification

Method: ten real routes were loaded in same-origin iframes at each width, allowed to settle until
body text rendered, then `documentElement.scrollWidth` vs `clientWidth` was measured. An earlier
run produced empty frames (`textChars: 0`) and was discarded as invalid; the results below are
from the corrected run.

| Width | Routes measured | Horizontal overflow | Navigation |
|---:|---:|---|---|
| 360 | 10 | **0 overflows** | Hamburger visible on all app routes; opens a 280 px drawer inside the 357 px viewport; landing menu opens with 5 links |
| 768 | 10 | **0 overflows** | Hamburger still visible on app routes (below the `lg` breakpoint) |
| 1024 | 10 | **0 overflows** | Hamburger still visible — the classic scrollbar leaves ~1011 px usable, below `lg` |
| 1280 | 10 | **0 overflows** | Desktop sidebar; hamburger absent |
| 1536 | 10 | **0 overflows** | Desktop sidebar; hamburger absent |

`scrollWidth` equalled `clientWidth` on every route at every width; the 347/357/755/1011 px
`clientWidth` values are iframe width minus the classic scrollbar, not layout overflow.

Routes covered: landing, dashboard, leads, lead detail, follow-ups, automation, analytics, AI,
settings, public enquiry. Marketing pages never show the app hamburger; that is intentional.

**Caveat:** this is iframe-based viewport emulation in Chromium, not physical devices or true
device emulation, and classic scrollbars shift the effective breakpoint (see §12).

---

## 10. Accessibility

Lighthouse (in-app browser, authenticated session where relevant):

| Page | Accessibility | Best practices | SEO | Notes |
|---|---:|---:|---:|---|
| Dashboard | **1.00** | 1.00 | 1.00 | was 0.94 / 1.00 / 0.80 before fixes |
| Landing | **1.00** | 1.00 | 1.00 | was 1.00 with a name-mismatch failure |
| Leads | **1.00** | 1.00 | 1.00 | re-measured after fixes |
| Lead detail | **1.00** | 1.00 | 1.00 | |
| Follow-ups | **1.00** | 1.00 | 1.00 | |
| Automation | **1.00** | 1.00 | 1.00 | |
| Analytics | **1.00** | 1.00 | 1.00 | |
| AI assistant | **1.00** | 1.00 | 1.00 | |
| Settings | **1.00** | 1.00 | 1.00 | |
| Public enquiry | **1.00** | 1.00 | 1.00 | first attempt hit a blank/crashed tab (0.37); a fresh tab measured 1.00 |

One invalid measurement is reported for transparency rather than discarded: an enquiry tab had
crashed with `ERR_NETWORK_IO_SUSPENDED`, Lighthouse audited the blank page and returned 0.37
accessibility. Re-opening the same URL in a fresh tab returned 1.00 with no failures.

### Fixed during Phase 9

| Issue | Lighthouse rule | Fix |
|---|---|---|
| Recharts SVG had `tabindex="0"` inside `aria-hidden` containers | `aria-hidden-focus` | `accessibilityLayer={false}` on all five charts (`DashboardPage.tsx`, `AnalyticsPage.tsx`) |
| Section cards used `<h3>` directly under the page `<h1>` | `heading-order` | Card titles are now `<h2>` with the same visual class (`Card.tsx`) |
| Account trigger's accessible name did not contain its visible initials | `label-content-name-mismatch` | Label is now `"QB account menu"` (`Topbar.tsx`) |
| Brand link's `aria-label` differed from visible "LeadFlow AI" | `label-content-name-mismatch` | `aria-label` kept only for the compact lockup (`Brand.tsx`) |
| No `robots.txt` | `robots-txt` (SEO) | Added `frontend/public/robots.txt` (disallows `/app` and `/api`) |
| Skip link moved the hash but not keyboard focus | manual | `<main id="main-content" tabIndex={-1}>` (`AppShell.tsx`) |

No visual redesign was involved: heading classes and chart props are unchanged visually.

---

## 11. Security checks

| Check | Method | Result |
|---|---|---|
| Cross-tenant reads/writes | Second workspace token against first workspace IDs (lead, notes, follow-up, AI summary) | **404 on all five**, no existence leak |
| Auth enforcement | No token / garbage token | **401** |
| Token lifecycle | Refresh rotation, reuse detection, logout revocation | Rotation and reuse detection pass; access token rejected after logout |
| CORS | Request with `Origin: http://evil.example` | **No** `Access-Control-Allow-Origin` header returned |
| Enquiry rate limit | Six rapid public submissions (limit 5/hour) | **429** once the window was full |
| Login rate limit / lockout | Covered by `tests/test_rate_limit.py` (7 tests: login, register, enquiry, authenticated) | Pass in suite; not re-probed live |
| Secret scan | Regex for Google API keys, private keys and `sk-` tokens across the repo (excluding venv/node_modules/dist) | **No matches** |
| Frontend bundle secret scan | `rg` for `GEMINI_API_KEY`, `gemini_api_key`, `AIza` in `src/` and `dist/` | **No references** |
| Python dependencies | `pip-audit -r requirements.txt` | **No known vulnerabilities** |
| Node dependencies | `npm audit --omit=dev` and full `npm audit` | **0 vulnerabilities** both |
| Ignore rules | `.gitignore` review | `.env`, databases, build output, venvs and caches ignored |

Not performed: HTTPS/TLS, security-header review (CSP/HSTS/X-Frame-Options), CSRF analysis,
penetration testing, and a dependency audit of the QA-only tools. The app runs over HTTP in
development only.

---

## 12. Analytics endpoint checks

The live E2E verifies that the analytics endpoints respond with the expected shape and counts for
the single seeded lead: `total_leads = 1`, `enquiries_in_period = 1`, one daily time-series point,
a non-empty source breakdown, and `200` from the follow-up statistics endpoint. The dashboard
checks similarly assert the seeded lead count, a seven-day trend series, and at least one recent
activity entry.

This is **endpoint and seeded-count verification, not an independent statistical audit**. Deeper
consistency is left to the five dashboard/analytics API unit tests and the frontend fixtures; no
metric was recomputed by hand and no load or volume test was run. The UI labels figures as
computed from workspace data.

---

## 13. Known issues (not fixed)

| # | Severity | Area | Issue |
|---:|---|---|---|
| 1 | Low | Frontend build | Single JS chunk is 1.02 MB (290 kB gzip); Vite warns over 500 kB. Code splitting is not implemented. |
| 2 | Low | Responsive | At a nominal 1024 px viewport, a classic scrollbar reduces usable width to ~1011 px, so the app stays in mobile-drawer mode. Expected from the `lg` breakpoint, but worth knowing for device testing. |
| 3 | Low | Accessibility | Lighthouse is automated and cannot catch screen-reader usability, focus order within complex widgets, or contrast on dynamic states. No manual NVDA/VoiceOver pass was done. |
| 4 | Low | Database resilience | A database outage prevents startup (fail-fast). The runtime 503 readiness path is unit-tested only. |
| 5 | Info | QA tooling | The in-app Lighthouse integration reports accessibility/best-practices/SEO only; no performance score or Core Web Vitals were produced. |
| 6 | Info | Delivery | Automation and notification delivery remains log-only by design; no email/SMS was sent or verified. |
| 7 | Info | Version control | All Phase 6–9 work is uncommitted; no commit, push or deployment was performed. |

---

## 14. Not verified

These were explicitly out of reach and must not be read as passing:

- **Live Gemini provider** — no key, no network call; key validity, quotas, model availability and
  real output quality are unverified. Only the fake provider/transport paths are covered.
- **Email/SMS/webhook delivery** — log-only by design; no external channel was exercised.
- **Production deployment** — no HTTPS, reverse proxy, process manager, PostgreSQL, backups or
  restore drill.
- **Cross-browser** — Chromium only (in-app browser). No Firefox, Safari or Edge runs.
- **Real mobile devices** — responsive checks used iframes, not physical devices or Playwright
  device emulation.
- **Screen-reader testing** — no manual assistive-technology pass.
- **Performance, concurrency and soak testing** — no load test, profiling or sustained run.
- **Playwright** — not installed/used; the live flow used the in-app browser plus an HTTP script.
- **Email/password reset end-to-end** — pages exist and are unit-tested, but no reset email was
  delivered because mail is not configured.

---

## 15. Baseline changes (reported, not hidden)

| Metric | Before Phase 9 | After Phase 9 | Reason |
|---|---:|---:|---|
| Backend tests | 262 | **268** | +6 API contract tests |
| Backend coverage | not measured | **94%** | First measurement |
| Frontend tests | 62 / 12 files | **62 / 12 files** | One assertion hardened; no tests added/removed |
| Typecheck / build | pass | **pass** | Re-run after fixes |
| OpenAPI | 50 paths / 61 operations | **50 / 61** | Unchanged; docs corrected instead |
| Migrations | 0003 head | **0003 head** | No schema change |
| Runtime dependencies | — | **unchanged** | QA tools installed in venv only |

Product-code changes made during this phase: six small accessibility/meta fixes (five charts,
card heading level, account-menu label, brand label, skip-link target, `robots.txt`). They were
re-checked with typecheck, unit tests, build and Lighthouse after the edits.

---

## 16. Reproduce

From the repository root unless noted:

```powershell
# Backend
cd backend
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m coverage run --source=app -m pytest -q
.\.venv\Scripts\python.exe -m coverage report -m --skip-empty
.\.venv\Scripts\alembic.exe check

# Contract tests only
.\.venv\Scripts\python.exe -m pytest tests/test_api_contract.py -q

# Live E2E (starts its own Uvicorn on 8031/8032 with a temp database)
.\.venv\Scripts\python.exe ..\tests\phase9_e2e.py

# Frontend
cd ..\frontend
npm run typecheck
npm test -- --run
npm run build

# Audits (QA-only)
cd ..\backend
.\.venv\Scripts\pip-audit.exe -r requirements.txt
cd ..\frontend
npm audit
```

Responsive and browser flows were driven manually through the in-app Chromium browser against
`http://127.0.0.1:5179` with the backend on `http://127.0.0.1:8033`; the measurement method and
results are recorded in §8–§10.

---

## 17. Recommendation

Phase 9 is complete. The product is functionally verified end-to-end without credentials and
without external services. Before Phase 10 (Deployment & Documentation), the team should:

1. Supply a real Gemini key in a secure environment if live AI verification is required.
2. Add code splitting before production hosting (the 1 MB chunk warning).
3. Decide whether a database outage should fail fast at startup or degrade at runtime, and test
   the chosen behaviour in deployment.
4. Run a real-device and cross-browser pass after deployment.

No Phase 10 work has started. Approval is requested to proceed.
