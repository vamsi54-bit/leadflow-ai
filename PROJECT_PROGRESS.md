# Project Progress — LeadFlow AI

Living status document. Updated at the end of **every** phase, before approval is requested.

**Last updated:** 2026-12-15
**Current phase:** 10 — Deployment & Documentation
**Overall status:** Phase 10 COMPLETED (prepared and locally verified; live provider deployment NOT performed), awaiting approval

---

## Phase tracker

| # | Phase | Status | Gate to pass |
|---|-------|--------|--------------|
| 0 | Environment Setup | COMPLETED | Toolchain verified, venv created, structure + docs in place |
| 1 | Product Architecture | COMPLETED | 4 architecture docs written, cross-checked 47/47; awaiting your approval |
| 2 | Design System & Frontend Foundation | COMPLETED | Component library + app shell render, responsive |
| 3 | Frontend Product Pages | COMPLETED | 10 page areas built on the design system |
| 4 | Backend Foundation | COMPLETED | FastAPI boots, models migrate, health check green, tests pass |
| 5 | Auth & Lead Management | COMPLETED | Auth + lead CRUD tested, data isolation enforced |
| 6 | Follow-up & Automation Engine | COMPLETED | Real triggers fire, executions logged, idempotent |
| 7 | Frontend ↔ Backend Integration | COMPLETED | Zero mock data in production flows |
| 8 | AI Integration | COMPLETED | Works with and without credentials |
| 9 | Testing & QA | COMPLETED | Suites green, report published (failures not hidden) |
| 10 | Deployment & Documentation | COMPLETED (prepared; live deployment not performed) | Deploy checklist complete, no secrets committed, runbooks published |

---

## Phase 0 — Environment Setup — COMPLETED

### Verified toolchain

| Tool | Version | Notes |
|------|---------|-------|
| OS | Windows 11 Home (15.7 GB RAM) | No GPU required by the stack |
| Node.js | v26.13.0 | Meets Vite 7 requirement (>= 20.19) |
| npm | 11.20.0 | Registry reachable |
| Python | 3.12.10 (pinned via `py -3.12`) | `py` default is 3.15 — deliberately avoided |
| pip | 26.3 (inside venv) | Upgraded from 25.0.1 |
| SQLite (stdlib) | 3.49.1 | Ships with Python, no install needed |
| Git | 2.55.0.windows.5 | Identity already configured |
| VS Code CLI | `D:\Microsoft VS Code\bin\code.cmd` | `code .` works from the repo root |
| Disk | D: 351.9 GB free | Project lives on D:, not the tight C: drive |

### Created

- `.gitignore` — excludes `.venv`, `node_modules`, `.env`, SQLite files, build output, caches
- `.env.example` — every config key as a documented placeholder; blanks mean "feature disabled"
- `frontend/.npmrc` — `save-exact=true` for reproducible installs
- `backend/.venv/` — Python 3.12.10 virtual environment (pip only, no app dependencies yet)
- `README.md`, `docs/SETUP.md`, `PROJECT_PROGRESS.md`, `MASTER_BUILD_PROMPT.md`
- Folder skeleton: `backend/app/{api,core,models,schemas,services,automation,ai,database}`, `tests/`, `docs/`

### Deliberately not done

- No FastAPI / SQLAlchemy install (Phase 4)
- No `npm create vite` or React dependencies (Phase 2)
- No database schema, no code, no GitHub remote
- No system configuration changed

### Known issues / notes

1. `py` launcher defaults to Python 3.15 and several Python versions are installed. Always use `py -3.12` or the venv interpreter to avoid resolving to 3.15.
2. Node 26 is a recent release. If a peripheral tool lags, exact version pinning is already configured.
3. `node_modules` and `.venv` are large; D: has ample headroom.

### Next phase recommendation

Phase 1 — Product Architecture. Produce `docs/ARCHITECTURE.md`, `docs/DATABASE_SCHEMA.md`, `docs/API_SPECIFICATION.md`, `docs/IMPLEMENTATION_PLAN.md` before any code is written.

---

## Phase 1 — Product Architecture — COMPLETED

### Delivered

| Document | Lines | Contents |
|---|---|---|
| `docs/ARCHITECTURE.md` | ~540 | Runtime topology, layering, tenancy, auth/session design, automation lifecycle, AI boundaries, frontend structure, security register, decision log, known limitations |
| `docs/DATABASE_SCHEMA.md` | ~670 | 13 tables with columns, types, defaults, CHECK constraints and indexes; ER diagram; canonical enum table; lead/follow-up state machines; SQLite→PostgreSQL notes; migrations, seeding, retention |
| `docs/API_SPECIFICATION.md` | ~810 | 55 endpoints, error code catalog, pagination/sorting/idempotency/rate-limit rules, request/response examples, normative analytics formulas, endpoint→page matrix, contract test plan |
| `docs/IMPLEMENTATION_PLAN.md` | ~370 | Phase 2–10 work packages with files and acceptance gates, dependency graph, risk register, testing strategy, effort ranges, change log |

### Key architectural decisions

1. **Workspace model.** Every account owns an `organizations` row; `organization_id` is on every
   tenant table and comes only from the verified token. Demo data is a normal organization with
   `is_demo = true`, so it is isolated by the same predicate as real data instead of by special
   cases. This gives real user-level isolation now and a team path later with no lead migration.
2. **Sessions.** Short-lived HS256 access token (60 min) plus an opaque refresh token stored only
   as a SHA-256 hash, rotated on every use, with reuse detection that revokes the whole family.
   Logout is therefore real, which long-lived JWTs cannot offer.
3. **One action per automation.** Five seeded workflows (`new_lead_acknowledgement`,
   `owner_new_lead_alert`, `follow_up_reminder`, `inactive_lead_detection`,
   `status_change_notification`) rather than a workflow DSL. Each run is independently retryable
   and observable.
4. **Idempotency as a database constraint.** `automation_runs.idempotency_key` is unique, so
   duplicate acknowledgement emails are prevented by the engine of record, not by a pre-check.
5. **In-process scheduler.** A 60-second `asyncio` tick inside FastAPI, with bounded batches.
   No Celery/Redis on a 16 GB Windows machine; the single-worker limitation is documented rather
   than hidden.
6. **AI writes suggestions, never leads.** Suggestions persist with an input hash and require a
   human Apply action, which is the only path that mutates a lead and is logged in `activities`.
7. **Honest email state.** Without a provider, notifications are recorded as `logged`; the API and
   UI must say "Recorded only — email provider not configured." No delivery is claimed.
8. **Derived, not stored, "overdue".** Overdue follow-ups are computed from `due_at`, so a stale
   flag can never appear in the UI.
9. **One metric implementation.** Every analytics number is defined normatively in the API spec
   and computed in a single service module, so the dashboard and analytics pages cannot disagree.
10. **Docs-first with a consistency gate.** Enum values, table names and endpoint coverage are
    machine-checked across the four documents before implementation starts.

### Verification performed

A throwaway Node script parsed all four documents (not committed — kept in the OS temp directory)
and asserted 47 invariants. All pass:

- 13 tables declared; every table referenced in the architecture document
- 14 enum sets identical in schema and referenced by the API spec
- all 6 lead statuses present in the transition diagram
- 55 endpoints documented; every one present in the frontend coverage matrix
- no camelCase JSON keys (snake_case everywhere)
- pagination cap, UTC storage, idempotency described consistently in every doc that needs them
- no unresolved placeholders (`TBD`/`FIXME`/`TODO`)
- security topics, demo metrics (248/42/18/67) and phases 2–10 all covered

Three genuine gaps were found and fixed during the check:
1. `AUTOMATION_KEY`, `AUTOMATION_TRIGGER` and the five workflow names were missing from the API
   spec — added as an explicit workflow table in §3.9.
2. `ACTOR_TYPE` and `NOTIFICATION_STATUS` values were not enumerated in the API spec — added.
3. Several endpoints used abbreviated paths in the coverage matrix (`/summary`,
   `/analytics/timeseries`) — expanded to full paths so Phase 7 can use the matrix as a checklist.

The enum appendix was also reformatted from a code block to a table because two long enum names
were misaligned and read poorly.

### Files created

- `docs/ARCHITECTURE.md`
- `docs/DATABASE_SCHEMA.md`
- `docs/API_SPECIFICATION.md`
- `docs/IMPLEMENTATION_PLAN.md`

### Files modified

- `PROJECT_PROGRESS.md` (this update)

### Dependencies installed

None. No application code written.

### Open questions for your review during approval

These are design choices worth confirming before Phase 2, because changing them later is more
expensive than changing them now:

1. **Email uniqueness is global.** Two institutes cannot register the same email address. Simple
   for v1; revisit if multi-user workspaces become a requirement.
2. **Lead status set is `new → contacted → qualified → converted` with `lost` and `archived`.** No
   "proposal"/"negotiation" stage. Correct for coaching enquiries, would need extension for
   longer B2B sales cycles.
3. **`archived` and `deleted_at` are separate.** Archive is a visible pipeline state; delete hides
   the row and purges after 30 days.
4. **Demo metrics are fixed** (248/42/18/67) and reproduced from a seeded dataset with a fixed
   random seed, so the dashboards show stable numbers.
5. **AI provider defaults to Google Gemini via REST** (no SDK dependency). Alternative free
   providers can be added behind the same `AIProvider` protocol.

### Known limitations recorded

- Single-process scheduler (documented upgrade path: separate scheduler + advisory lock)
- No email verification, MFA, invitations, imports, attachments, real-time updates
- Email delivery requires a configured provider; otherwise `logged`
- AI quality and free-tier limits are provider-dependent
- Per-user data export is manual until after v1

### Next phase recommendation

**Phase 2 — Design System and Frontend Foundation.** This is where visual quality is decided:
design tokens, component primitives, the app shell, and `docs/DESIGN_SYSTEM.md`. It installs the
frontend toolchain (React, Vite, Tailwind) — the first dependency installation of the project,
and the first thing this progress log will record as a real environment change.

---

## Phase 2 — Design System & Frontend Foundation — COMPLETED

### Delivered

| File / area | Purpose |
|---|---|
| `docs/DESIGN_SYSTEM.md` | Visual contract: measured palette, type scale, spacing, elevation, motion, component states, layout rules, accessibility targets, rejected anti-patterns |
| `frontend/src/styles/tokens.css` | Tailwind v4 `@theme` tokens — the only place hex values live |
| `frontend/src/styles/globals.css` | Base styles, one focus treatment, scrollbars, reduced-motion handling |
| `frontend/src/utils/cn.ts`, `focus.ts` | Class merging; shared focus-trap utilities |
| `frontend/src/components/ui/` | Button, Input, Textarea, Select, Checkbox, Switch, Badge/StatusBadge, Card, Table, MetricCard, Pagination, Spinner |
| `frontend/src/components/ui/` (overlays) | Dialog, DropdownMenu, Popover, Tooltip, Toast + `toast-context.ts`, Skeleton, EmptyState, ErrorState |
| `frontend/src/layouts/AppShell.tsx` | Skip link, desktop sidebar, collapse state, mobile drawer, content column |
| `frontend/src/components/shell/` | Sidebar (240 / 68 / 280 px states) and Topbar |
| `frontend/src/App.tsx` | Route tree under `/app`; `/` redirects to `/app` until the Phase 3 landing page |
| `frontend/src/config/navigation.ts` | Single navigation and route-title source |
| `frontend/src/pages/` | Honest Phase 3 route placeholders, 404 page |
| `frontend/src/pages/dev/Components.tsx` | Development-only gallery exercising every component and state |
| `frontend/src/**/*.test.tsx` | 7 test files, 26 tests |
| `frontend/package.json`, `package-lock.json` | Exact pins and reproducible lockfile |

### Dependencies installed

25 direct dependencies (11 runtime, 14 dev), all exact-pinned. `npm install` added 159 packages
in 35 s with **0 vulnerabilities**.

- **Runtime:** react 19.3.1, react-dom 19.3.1, react-router-dom 7.18.7, lucide-react 1.88.0,
  recharts 3.11.3, react-hook-form 7.93.0, zod 4.6.7, @hookform/resolvers 7.0.12, clsx 2.1.1,
  tailwind-merge 3.7.3, @fontsource-variable/inter 5.3.1.
- **Dev:** vite 8.4.1, @vitejs/plugin-react 6.3.1, typescript 5.9.3, tailwindcss 4.3.5,
  @tailwindcss/vite 4.3.5, vitest 5.1.2, jsdom 31.0.1, @testing-library/react 16.3.3,
  @testing-library/dom 10.4.2, @testing-library/jest-dom 8.0.0, @testing-library/user-event 14.6.14,
  @types/node 26.6.11, @types/react 19.3.3, @types/react-dom 19.3.0.

No UI kit, CSS-in-JS library, state manager or linting stack was added. TypeScript is 5.9.3 rather
than the 7.0 native compiler for compatibility with current React 19 typings.

### Design decisions

1. **Warm neutral workspace.** Canvas `#F7F5F1`, white surfaces, charcoal-navy sidebar
   `#171A20`, one blue accent `#3465E0`. Every text pair was measured; the lowest shipped
   contrast is 4.70:1 (success text on its tint), above WCAG AA.
2. **Inter Variable, self-hosted.** `@fontsource-variable/inter` emits local woff2 files; there is
   no Google Fonts request and no network dependency at runtime.
3. **Tailwind v4 CSS-first tokens.** No `tailwind.config.js`. Components use semantic utilities
   (`bg-canvas`, `text-ink-tertiary`, `shadow-md`) and never hardcode hex values.
4. **Sidebar behaviour.** 240 px expanded, 68 px icon rail with tooltips, persisted in
   `localStorage`; below 1024 px it becomes a 280 px drawer with an overlay.
5. **Density over decoration.** 10 px card radii, 44 px table rows, 13–14 px body text,
   1 px borders and near-invisible shadows. No gradients, glass, emoji or decorative charts.
6. **No fabricated product data.** Route placeholders state what is scheduled and why; the
   gallery's sample values are explicitly labelled illustrative. `recharts` is installed but not
   used until real series data exists in Phase 3.
7. **Routes follow the approved architecture.** The authenticated shell and every product route
   live under `/app`; `/` is a temporary redirect that the Phase 3 landing page replaces. This
   avoids a route migration once public pages exist.

### Verification

| Check | Result |
|---|---|
| `npm run typecheck` | Pass, no errors |
| `npm test` | 7 files, **26 tests pass** (Button, Input, Badge, Dialog, Table, Toast, AppShell) |
| `npm run build` | Pass — 2,236 modules, CSS 33.46 kB (7.29 kB gzip), JS 366.84 kB (115.80 kB gzip) |
| Responsive widths | 360, 768, 1024, 1280 and 1536 px: zero horizontal overflow; drawer inert below 1024 |
| Lighthouse (gallery) | Accessibility **100**, best practices **100**; only `robots.txt` missing, a deployment concern |
| Desktop layout | Reviewed at 1440 px: expanded sidebar, topbar, content width and padding |
| Collapsed layout | Reviewed at 1440 px with persisted rail: icons, active state, footer controls |
| Mobile layout | Reviewed with true 390 px emulation; zero horizontal overflow (`scrollWidth = clientWidth`) |
| Mobile drawer | Opens over an overlay, locks body scroll, navigation and footer reachable |
| Dialog | Reviewed open state: overlay, 480 px panel, focus moved in, Escape closes |
| Popover | Reviewed open state: anchored panel, checkboxes, primary action |
| Console | No errors or warnings on dashboard, gallery or dialog |

### Defects found during visual and accessibility review, then fixed

1. **Placeholder text contrast was 2.63:1** (`ink-disabled`). Placeholders are text and must meet
   AA; switched to `ink-tertiary` (5.00:1) and updated the design document.
2. **Archived badges at 70% opacity** fell below AA at 12 px. Removed the opacity; the neutral
   tone and label already distinguish the state.
3. **Dropdown triggers had no accessible name** (icon-only span inside a button). The trigger now
   takes the menu label, so row actions announce "Actions for Ananya Rao".
4. **The closed off-canvas drawer remained in the tab order**, and the open drawer did not trap
   focus. The sidebar is now `inert` + `aria-hidden` below 1024 px while closed, traps Tab while
   open, focuses its close control on open, and returns focus to the menu button on close.
5. **The AI navigation item used the Sparkles icon**, which the design document itself rejects as
   an "AI magic" cliché. Replaced with a message icon.
6. **Three documentation mismatches** were corrected: switch semantics (`button[role=switch]`,
   not an input), placeholder token, and button active state. The deferred topbar search is now
   explicitly documented as Phase 3 rather than listed as an existing control.
7. **`cn()` silently deleted text colours.** tailwind-merge did not recognise the custom names
   `text-body`, `text-small` and friends, classified them as text colours, and removed the later
   `text-white` from primary and danger buttons. Axe measured ink-on-blue at 3.31:1 and
   ink-on-red at 3.04:1; badges also lost `text-caption` (14 px instead of 12 px). The helper now
   registers every semantic size in the font-size group, so colour and size compose correctly.
   Caught only because Lighthouse was run, not by the compiler.
8. **The type scale carried no weight.** `text-h1`, `text-h2` and the rest set size and tracking
   but left headings at 400. Each token now declares its weight (600 for display/headings/metrics,
   500 for labels and captions), so a single utility produces the documented style.
9. **The shell was mounted at `/`**, while `ARCHITECTURE.md` places product routes under `/app`.
   Moved now, before public pages exist; `/` temporarily redirects to `/app`.
10. **Toast and its hook shared one module**, so Fast Refresh could not update the file and the
    gallery briefly lost its provider while editing. The context and `useToast` now live in
    `toast-context.ts`; `Toast.tsx` exports components only.

### Known limitations

- Product pages, charts and forms are not built; every authenticated route renders a labelled
  Phase 3 placeholder.
- `/` is a temporary redirect until the Phase 3 landing page exists.
- Topbar search is deliberately not rendered until it has real behaviour.
- Dark mode is out of scope; tokens are structured so it can be added without touching components.
- Node 26 is newer than the current LTS. Exact pins make a fallback controlled, but it has not
  been exercised.
- The gallery route exists only in development builds and is not linked in production.
- The Table primitive scrolls horizontally below 768 px rather than guessing a stacked layout;
  list pages will render card rows on phones in Phase 3.
- No Git commit has been made and the repository remains local, per the earlier decision.

### Files modified outside `frontend/`

- `docs/DESIGN_SYSTEM.md` — created; status and accessibility notes updated after review.
- `PROJECT_PROGRESS.md` — this update.

### Next phase recommendation

**Phase 3 — Frontend Product Pages.** Build the eight product surfaces on the verified shell:
Dashboard, Leads list, Lead detail, Follow-ups, Automation, Analytics, AI Assistant, Settings,
using the component gallery as the visual reference and mock data only behind the adapter that
Phase 7 will delete. No backend work in Phase 3; that begins in Phase 4.

---

## Phase 3 — Frontend Product Pages — COMPLETED

### Delivered

The landing page, every authentication screen, the public enquiry form, the product shell and all
eight product screens are implemented. Every visible control performs an action; nothing is a
decorative button or a dead link.

| Surface | Route | What works |
|---|---|---|
| Landing | `/` | Header anchors (`Product`, `Workflows`, `Automation`, `Analytics`), login/register/pricing CTAs, honest trust strip and data-derived product statements. No invented customers, logos, testimonials or metrics. |
| Login | `/login` | Validation, wrong-password error, demo-credential sign-in, forgot-password link, redirect back to the intended protected route. |
| Register | `/register` | Name, organisation, email and password validation (10–128 chars, letter + digit), duplicate-email error, sign-in after creation. |
| Forgot password | `/forgot-password` | Always-neutral confirmation, account lookup in the mock, reset-link navigation. |
| Reset password | `/reset-password` | Token check, password rules, confirmation; the mock account password really changes for the session. |
| Dashboard | `/app` | 7/30/90-day window, five metrics, acquisition chart, source split, next follow-ups, recent activity, add-lead dialog. All numbers derive from the mock dataset. |
| Leads | `/app/leads` | URL-backed search, status/priority/source/owner/follow-up filters, sorting, pagination (10/page), row selection, bulk status/archive, create/edit/delete, archive/restore, keyboard-accessible menus. Mobile card rows below 768 px. |
| Lead detail | `/app/leads/:leadId` | Contact/enquiry summary, immediate pipeline status changes, notes (add/edit/delete), follow-up schedule/complete/cancel, AI suggestion area, edit/delete lead, archived banner and restore. |
| Follow-ups | `/app/follow-ups` | All/Today/Overdue/Upcoming/Completed scopes, owner filter, pagination, complete, reschedule, cancel, reopen, shared follow-up dialog with quick-time options. |
| Automation | `/app/automation` | Five workflow cards, enable/disable switch, configure dialog with template validation, run history, workflow/status filters, pagination. Delivery state is labelled `Recorded only`. |
| Analytics | `/app/analytics` | 7/30/90-day and custom ranges, tabular summary, conversion funnel/cohort definitions, acquisition trend, source performance, follow-up completion, owner table and export-free honest notes. |
| AI Assistant | `/app/ai` | AI status notice, kind/status filters, seeded suggestions explicitly marked `Stored sample`, apply/dismiss, reply and summary copy, disabled generation until a provider exists. |
| Settings | `/app/settings` | Profile, organisation form and validation, public enquiry link copy/open, build information, demo reset, sign out. Reset restores 248 leads / 320 follow-ups and returns to the dashboard. |
| Public enquiry | `/enquiry/:formKey` | Required-field and email validation, success state, duplicate-enquiry merge notice, invalid-key 404. No authentication required. |
| Not found | `/app/*`, public fallback | Route error boundary and public 404 with working navigation home. |

### Data and architecture

- `src/types/api.ts` + `src/services/contracts.ts` define the typed service contract; `src/services/mock/`
  and `src/services/real.ts` implement it. `VITE_USE_MOCKS` selects the adapter and production refuses
  mock mode.
- `src/services/mock/fixtures.ts` generates deterministic, fictional Verma Academy data. At the
  7-day view the baseline remains **248 active leads, 6 archived, 42 created, 18 due, 4 overdue,
  67 converted, 27.0%**.
- Domain constants, select options and Zod schemas live in `src/config/`; async state is handled by
  `src/hooks/useAsync.ts`; all dates and numbers use `src/utils/format.ts`.
- Auth is mock-only but guarded: demo account `demo@leadflow.test` / `leadflow1234`, in-memory
  registered accounts, protected routes, session persistence in `localStorage`, and a real
  forgot/reset flow for the current tab.
- Archived leads are opt-in. The default list and its total exclude them, so the list reports 248
  active records; `status=archived` returns the 6 archived records.
- Follow-up buckets use organisation-timezone day boundaries: overdue = pending before start of
  today; due = pending by end of today.
- Copy actions use `copyText()` with an `execCommand('copy')` fallback because the automated
  browser denies `navigator.clipboard`.

### Verification

| Check | Result |
|---|---|
| `npm run typecheck` | Pass, no errors |
| `npm run test` | **50 tests across 10 files, all pass** |
| `npm run build` | Pass — 2,891 modules; CSS 47.42 kB (9.36 kB gzip), JS 1,031.15 kB (294.26 kB gzip) |
| Console | No errors on landing, dashboard, leads, lead detail, follow-ups, automation, analytics, AI, settings, public enquiry or 404 routes |
| Responsive | 360, 768, 1280 and 1536 px checked on every route; zero page-level horizontal overflow. At 768–1023 px the dense lead/run tables scroll inside their card, as specified by `DESIGN_SYSTEM.md`; card rows appear below 768 px. |
| Auth guard | Anonymous visits to `/app/*` redirect to `/login`; authenticated visits to `/login` and `/register` redirect to `/app`. |
| Public guard | Invalid enquiry keys render the public 404; valid keys render the form without a session. |

### Manual click-through recorded

| Area | Interactions exercised |
|---|---|
| Landing | All section anchors, login, register, pricing/CTA links, footer links. |
| Login | Empty submit, malformed email, wrong password, demo credentials, show/hide password, forgot link, redirect after login. |
| Register | Empty submit, short password, mismatched confirmation, duplicate email, successful registration. |
| Forgot/reset | Unknown email neutral response, reset link, invalid/short password, successful reset, login with the new password. |
| Dashboard | 7/30/90-day switch, add lead, next-follow-up and activity links. |
| Leads | Search, every filter, clear filters, sort, pagination, select all/one, bulk archive, create, edit, delete, archive/restore, row menu, mobile cards. |
| Lead detail | Back link, edit, status change, add/edit/delete note, schedule/complete/cancel follow-up, archived restore, delete lead, AI section. |
| Follow-ups | Scope tabs, owner filter, complete, reschedule (quick option + save), cancel (confirm), reopen (success and duplicate-pending error), pagination. |
| Automation | Toggle, configure, invalid template variable, save, filters, pagination, disabled-provider notice. |
| Analytics | 7/30/90/custom ranges, empty range, chart/table rendering. |
| AI | Filters, apply, dismiss, copy reply/summary, disabled generate control and honest provider notice. |
| Settings | Copy public link, open form, save organisation, validation, reset demo data, sign out. |
| Public enquiry | Empty submit, invalid email, success, duplicate email/phone, invalid key 404. |

### Defects found during Phase 3 QA, then fixed

1. **Dashboard overflowed by 45 px at 360 px.** The bottom cards sat in an implicit auto-sized
   grid, so the follow-up row's minimum content widened the page. Explicit single-column grids now
   cap the track at the viewport.
2. **AI filters overflowed by 12 px at 360 px.** Two selects inside a non-shrinking card action
   group could not wrap below the title. `CardHeader` now wraps actions and caps them at the card
   width; the select group stacks cleanly.
3. **Automation run filters overflowed by 164 px and Settings by 131 px at 360 px.** The same
   implicit-grid and action-group causes were fixed with `grid-cols-1` and the shared header wrap.
4. **Seeded Reopen always failed.** Every completed follow-up belonged to a lead that also had a
   pending follow-up, so the duplicate-pending rule made the action impossible to use. History is
   now seeded on leads without an open successor; the API still rejects genuine duplicates, and a
   test covers the successful reopen plus the duplicate guard.
5. **Clipboard writes were denied in the automated browser.** Added the legacy fallback so copy
   actions still complete and show their toast.

### Limitations and deviations

- Frontend only. No backend, database, real authentication, email provider or AI provider exists;
  all changes live in browser memory and a reload restores the seed. Nothing is sent anywhere.
- AI generation is honestly unavailable until a provider is configured. Seeded suggestions are
  labelled `Stored sample` / `stored demo suggestion — not generated live`; Apply and Dismiss work.
- Automations execute in the mock and record a run, but delivery is always `Recorded only`;
  the UI never claims an email was sent.
- The production JS chunk is 1,031 kB (294 kB gzip), above Vite's 500 kB warning. Route-level
  code splitting is a sensible Phase 9 optimisation; it was not added here to avoid destabilising
  the approved Phase 3 test matrix.
- The lead table intentionally scrolls horizontally at 768–1023 px instead of stacking, matching
  `DESIGN_SYSTEM.md`; stacked card rows are used below 768 px.
- Reopening keeps the original due time, so a reopened overdue follow-up returns to the overdue
  bucket. This is deliberate: the mock does not invent a new appointment time.
- Mock reset-password changes the in-memory account for the tab; it is not a security boundary.
  The demo password was restored to `leadflow1234` after testing.
- No Git commit and no remote, per the project decision. No dependencies were added in Phase 3.

### Files created or substantially changed in Phase 3

- `frontend/src/services/{contracts,index,real,errors}.ts`, `frontend/src/services/mock/{index,fixtures,mock.test}.ts`
- `frontend/src/types/api.ts`, `frontend/src/config/{domain,validation}.ts`, `frontend/src/hooks/*`
- `frontend/src/auth/*`, `frontend/src/utils/{format,clipboard}.ts`
- `frontend/src/components/products/*`, `frontend/src/components/shell/*`, `frontend/src/components/ui/Card.tsx`
- `frontend/src/layouts/{MarketingLayout,AuthLayout}.tsx`, `frontend/src/App.tsx`
- `frontend/src/pages/LandingPage.tsx`, `frontend/src/pages/auth/*`, `frontend/src/pages/public/PublicEnquiryPage.tsx`,
  `frontend/src/pages/app/*`, `frontend/src/pages/{RouteErrorPage,PublicNotFoundPage}.tsx`
- `frontend/src/pages/{pages.test.tsx,auth-pages.test.tsx}`, `frontend/src/test/setup.ts`
- `PROJECT_PROGRESS.md`

### Next phase recommendation

**Phase 4 — Backend Foundation.** FastAPI application factory, SQLAlchemy models and Alembic
migrations, health endpoint, configuration, logging and the first backend tests. Phase 4 is not
started and will not begin until this Phase 3 report is approved.

---

## Phase 4 — Backend Foundation — COMPLETED

### Delivered

| Area | What exists |
|---|---|
| Application factory | `app/main.py` — `create_app(settings)`, lifespan DB check, engine/session on `app.state`, CORS, request-id middleware, exception handlers, Swagger/ReDoc/OpenAPI at the documented paths |
| Configuration | `app/core/config.py` — one typed `Settings` object, root `.env` + `backend/.env`, production guards for `DEBUG` and `JWT_SECRET_KEY`, SQLite path resolution to `backend/data/` |
| Logging | `app/core/logging.py` — UTC timestamps, request id on every line, Uvicorn handlers unified |
| Errors | `app/core/errors.py` — domain exception hierarchy and the single `{"error": {...}}` envelope for 400/401/403/404/405/409/413/415/422/429/500/503 |
| Middleware | `app/core/middleware.py` — validated or generated `X-Request-ID` on every response |
| Rate limiting | `app/core/rate_limit.py` — sliding window over `rate_limit_events`, hashed identifiers, headers, pruning; not yet wired to routes |
| Database layer | `app/database/` — engine/session factory, `get_db`, `session_scope`, SQLite FK enforcement, `UTCDateTime`, naming convention, readiness check, explicit dev schema helpers |
| Models | All **13** documented tables: organizations, users, sessions, password_reset_tokens, leads, lead_notes, follow_ups, activities, automations, automation_runs, notifications, ai_suggestions, rate_limit_events |
| Schemas | Pydantic v2 contracts for common envelopes/pagination, organization, user, lead, follow-up, note, activity, automation, run, notification and AI suggestion; `metadata` alias handled |
| Migrations | Alembic configured, initial revision `0001_initial_schema`, batch mode for SQLite, URL from settings, every model imported |
| API | Unversioned `/health` and `/health/ready`; empty `/api/v1` router reserved for Phase 5; `/api/docs`, `/api/redoc`, `/api/openapi.json` |
| Tests | 97 tests across 7 files, database built from the real migration |
| Docs | `docs/BACKEND.md`; README, SETUP and this progress record updated |

### Dependencies installed

Exact pins, installed into the existing `backend/.venv`:

- Runtime: fastapi 0.166.0, uvicorn 0.56.0, pydantic 2.14.4, pydantic-settings 2.16.4,
  email-validator 2.4.0, SQLAlchemy 2.0.59, alembic 1.20.1.
- Dev: pytest 9.2.0, httpx 0.29.0, ruff 0.17.6.

No paid services, no database server and no external API were used.

### Decisions taken in this phase

1. **All 13 tables now, not only the eight named in the phase prompt.** `sessions` and
   `password_reset_tokens` are required by the approved auth design, and `notifications`,
   `ai_suggestions` and `rate_limit_events` are required by later phases. Creating them now avoids
   a second "initial" migration immediately in Phase 5.
2. **The app never creates tables implicitly.** Startup verifies `SELECT 1` and warns about missing
   tables; `alembic upgrade head` remains the only schema path. Tests build their database by
   running the migration, so drift fails the suite.
3. **No module-level engine or session global.** The factory owns both and publishes them on
   `app.state`, so tests can construct an app against a temporary SQLite file without touching
   development data.
4. **Portable enum constraints.** String columns plus `CHECK (col IN (...))` instead of native
   database enums, identical on SQLite and PostgreSQL.
5. **A custom `UTCDateTime`.** SQLite stores naive strings, so the type normalises writes to UTC and
   reattaches UTC on read. Tests cover naive inputs, non-UTC offsets and reloads.
6. **Deterministic constraint names.** A SQLAlchemy naming convention gives Alembic stable names for
   primary, unique, check and foreign-key constraints.
7. **One error shape.** Domain errors are raised by application code; handlers translate them. The
   generic 500 handler logs the traceback and returns no internal detail.
8. **The 503 readiness path is a first-class domain error**, exercised by a test that points SQLite
   at a directory it cannot open.
9. **Rate limiting is implemented but not attached.** Phase 5 wires it to login and the public
   enquiry endpoint; the primitive and its clock injection are tested now.
10. **No hardcoded credentials.** The template JWT value is explicitly recognised as insecure and
    rejected when `APP_ENV=production`.

### Verification performed

| Check | Command | Result |
|---|---|---|
| Lint | `.\.venv\Scripts\ruff.exe check .` | **All checks passed** |
| Test suite | `.\.venv\Scripts\python.exe -m pytest` | **97 passed**, 1 third-party deprecation warning |
| Migration up | `.\.venv\Scripts\alembic.exe upgrade head` | 13 tables + `alembic_version` |
| Migration down | `.\.venv\Scripts\alembic.exe downgrade base` | all business tables dropped |
| Migration up again | `.\.venv\Scripts\alembic.exe upgrade head` | 13 tables restored |
| Uvicorn startup | `python -m uvicorn app.main:app --port 8000` | `Application startup complete` |
| Liveness | `GET /health` | `200 {"status":"ok","version":"0.1.0","time":"2026-12-10T11:59:22.381449Z"}` |
| Readiness | `GET /health/ready` | `200 {"status":"ok","database":"ok"}` |
| Swagger | `GET /api/docs` | `200 text/html` |
| OpenAPI | `GET /api/openapi.json` | `200`, title `LeadFlow AI API`, version `0.1.0`, paths `[/health, /health/ready]` |
| Unknown versioned route | `GET /api/v1/nope` | `404` with the standard envelope and request id |
| CORS preflight | `OPTIONS /health` from `http://localhost:5173` | `200`, `Access-Control-Allow-Origin: http://localhost:5173` |

Test distribution: config 19, app/API 17, database 10, models 16, schemas 26, rate limiter 7,
migrations 2.

### Defects found during Phase 4, then fixed

1. **`get_db` was annotated without a `Request` type**, so FastAPI treated `request` as a required
   query parameter and the dependency route returned `422`. The parameter is now `Request` from
   Starlette and a test covers the dependency directly.
2. **Alembic could not reflect `DESC` expression indexes on SQLite**, which would have produced
   noisy autogenerate diffs and fragile batch operations. Replaced with ordinary composite indexes;
   descending scans still use the same B-tree on SQLite and PostgreSQL.
3. **The generated migration used `server_default=sa.text('0')`/`('1')` for booleans** and fully
   qualified `app.database.types.UTCDateTime`. Rewritten to `sa.false()`/`sa.true()` and an
   explicit `UTCDateTime` import so the same revision is readable and portable.
4. **A model test accessed a lazy relationship after the session closed**, raising
   `DetachedInstanceError`. The assertion now runs inside the session, which reflects how the API's
   dependency-scoped session behaves.
5. **The CORS test looked for `Access-Control-Expose-Headers` on a preflight**, where the browser
   specification does not send it. Split into a preflight assertion and an actual-response
   assertion for `X-Request-ID`.

### Scope boundaries (intentional)

- No registration, login, refresh, logout or password-reset **business logic** — only the tables
  and schemas those endpoints will use.
- No lead, note, follow-up, automation, analytics or AI endpoints. `/api/v1` is mounted and empty.
- No scheduler, no automation execution, no email delivery and no AI provider call.
- No seed or demo data.
- No frontend changes; `real.ts` still targets paths without `/api/v1`, which Phase 7 will correct
  together with `VITE_API_BASE_URL`.

### Known limitations

- The API is a foundation: it cannot manage a lead yet.
- The single-process scheduler is not implemented; the architecture decision remains in force for
  Phase 6.
- `backend/data/leadflow.db` exists locally as disposable development state and is git-ignored.
- The test client emits one Starlette deprecation warning about `httpx` vs `httpx2`; it does not
  affect behaviour, and the stack is exact-pinned. Revisit when `httpx2` is adopted upstream.
- No Git commit or remote exists, per the project decision. All Phase 4 work is uncommitted.

### Files created or substantially changed in Phase 4

- `backend/requirements.txt`, `backend/requirements-dev.txt`
- `backend/pyproject.toml`, `backend/alembic.ini`, `backend/alembic/env.py`,
  `backend/alembic/script.py.mako`, `backend/alembic/versions/0001_initial_schema.py`
- `backend/app/main.py`
- `backend/app/core/{config,logging,middleware,errors,rate_limit,__init__}.py`
- `backend/app/database/{base,types,session,initialization,__init__}.py`
- `backend/app/models/{enums,mixins,organization,user,auth,lead,note,follow_up,activity,automation,notification,ai,rate_limit,__init__}.py`
- `backend/app/schemas/{validators,common,organization,user,lead,follow_up,note,activity,automation,ai,__init__}.py`
- `backend/app/api/{router,__init__}.py`, `backend/app/api/routes/{health,__init__}.py`
- `backend/tests/{conftest,test_config,test_app,test_database,test_models,test_schemas,test_rate_limit,test_migrations}.py`
- `docs/BACKEND.md`
- `README.md`, `docs/SETUP.md`, `PROJECT_PROGRESS.md`

### Next phase recommendation

**Phase 5 — Auth & Lead Management.** Registration, login, refresh/logout, password reset, tenant
isolation, and lead/note/follow-up CRUD on top of this foundation. Phase 5 will not begin until
this Phase 4 report is approved.

---

## Phase 5 — Auth & Lead Management — COMPLETED

### Delivered

| Area | Result |
|---|---|
| Registration | Creates organization + owner, hashes the password with Argon2id, provisions 5 automations (2 enabled), returns access + refresh tokens |
| Login | Email/password → tokens; unknown email and wrong password both return `401 invalid_credentials` |
| Sessions | 60-minute HS256 access tokens; 7-day opaque refresh tokens stored as SHA-256 hashes; rotation, expiry, revocation and `token_reused` family revocation |
| Protected routes | Bearer auth validates signature, expiry, active user, workspace match and session state |
| Logout | Current session, a supplied refresh token, or all devices |
| Password reset | Single-use hashed token, 30-minute expiry, earlier tokens invalidated, all sessions revoked on success |
| Organization authorization | `organization_id` only from the verified token; cross-workspace resources return `404` |
| Leads | Create/read/list/update/soft-delete; search, status/priority/source/owner/follow-up/date filters; sort; pagination |
| Bulk actions | Archive, restore, set status, set priority, assign; partial success with per-id reasons |
| Notes | List/create/update/delete, author or owner permission, nested aliases |
| Activity | Append-only feed with type filters and pagination |
| Metadata | `/meta/enums` for the frontend |
| Database | No schema change; Phase 4 migration remains authoritative |
| Dependencies | Added `argon2-cffi==25.1.0`, `PyJWT==2.15.1`, `tzdata==2026.6` |

### API added under `/api/v1`

- `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`
- `GET /auth/me`, `PATCH /auth/me`
- `POST /auth/password/forgot`, `POST /auth/password/reset`
- `GET /organizations/me`, `PATCH /organizations/me`
- `GET /leads`, `POST /leads`, `GET /leads/{lead_id}`, `PATCH /leads/{lead_id}`,
  `DELETE /leads/{lead_id}`, `POST /leads/bulk`
- `GET /leads/{lead_id}/notes`, `POST /leads/{lead_id}/notes`
- `PATCH /notes/{note_id}`, `DELETE /notes/{note_id}` plus nested note aliases
- `GET /leads/{lead_id}/activity`
- `GET /meta/enums`

### Security measures

- Argon2id (64 MiB, t=3, p=4); dummy verification for unknown emails to reduce timing leaks.
- JWT secret only from environment settings; production rejects placeholder/short secrets.
- Refresh/reset tokens are 256-bit opaque values; only SHA-256 hashes are stored.
- Every authenticated request re-checks the session row, so logout and password reset invalidate
  access immediately.
- Refresh-token reuse revokes the whole `family_id` and returns `401 token_reused`.
- `organization_id` is never accepted from a client; every lead/note/activity query is tenant-scoped.
- Password reset never reveals whether an email exists; all outcomes return `202`.
- Rate limits: register 5/hour/IP, login 10/15 min per IP+email, forgot 3/hour/email,
  refresh 60/hour/family, authenticated 600/hour/user.
- Status transitions are server-validated; `converted_at` and `last_contacted_at` are derived.
- Notes are editable/deletable by their author or the workspace owner only.

### Database changes

No new tables or columns were needed. Phase 5 uses the existing `users`, `sessions`,
`password_reset_tokens`, `organizations`, `leads`, `lead_notes`, `activities`, `automations`,
`automation_runs` and `rate_limit_events` tables. Lead creation records one `lead_created` activity
and one queued run per enabled `lead_created` automation; execution is intentionally deferred to
Phase 6.

### Verification performed (actual results)

| Check | Command | Result |
|---|---|---|
| Lint | `.\.venv\Scripts\ruff.exe check .` | **All checks passed** |
| Test suite | `.\.venv\Scripts\python.exe -m pytest -q` | **152 passed**, 1 third-party deprecation warning |
| Migration up | `.\.venv\Scripts\alembic.exe upgrade head` | 13 business tables + `alembic_version` |
| Migration down | `.\.venv\Scripts\alembic.exe downgrade base` | all business tables dropped |
| Migration up again | `.\.venv\Scripts\alembic.exe upgrade head` | 13 tables restored |
| Uvicorn startup | `python -m uvicorn app.main:app --port 8010` | `Application startup complete` |
| Health | `GET /health` | `200 {"status":"ok","version":"0.1.0",...}` |
| Register/me | `POST /auth/register` → `GET /auth/me` | `201` then `200`; workspace + owner returned, no password/hash |
| Lead create | `POST /leads` | `201`; phone `+91 98765-43210` normalised to `+919876543210`, source `phone`, status `new` |
| Note create | `POST /leads/{id}/notes` | `201` |
| Search | `GET /leads?q=smoke&sort=priority:desc` | `200`, total `1` |
| Refresh | `POST /auth/refresh` | `200`, rotated; previous access token then `401` |
| Organization | `GET /organizations/me` | `200`, absolute `public_form_url` |
| Metadata | `GET /meta/enums` | `200`, 6 statuses |
| Swagger | `GET /api/docs` | `200 text/html` |
| OpenAPI | `GET /api/openapi.json` | `200`, title `LeadFlow AI API`, version `0.1.0`, 18 paths |

Test distribution: Phase 4 baseline 97; Phase 5 adds 7 security, 23 auth, 18 lead, 7 organization/meta
tests.

### Known limitations

- Only the `owner` role exists in v1; invitations/member logins arrive later.
- Password-reset links are logged to the development console until an email provider exists.
- `lead_status_changed` automation runs are not queued yet; Phase 6 adds that ledger and delivery.
- Soft-deleted leads remain in the database until the retention purge is implemented.
- Refreshing a token revokes the previous access token immediately; clients must use the new pair.
- The test client still emits one Starlette/httpx deprecation warning; behaviour is unaffected.

### Files created or substantially changed in Phase 5

- `backend/app/core/{config,errors,security}.py`
- `backend/app/api/{deps,query,router}.py`,
  `backend/app/api/routes/{auth,organizations,leads,notes,activity,meta}.py`
- `backend/app/schemas/{auth,lead,organization,validators,__init__}.py`
- `backend/app/services/{auth,leads,organizations,automations,__init__}.py`
- `backend/app/main.py`
- `backend/tests/{conftest,test_security,test_auth_api,test_leads_api,test_organizations_api}.py`
- `backend/requirements.txt`, `.env.example`
- `docs/BACKEND.md`, `docs/SETUP.md`, `README.md`, `PROJECT_PROGRESS.md`

### Scope boundaries (intentional)

- No frontend integration, no mock replacement, no Phase 6 work.
- No automation execution, scheduler, email delivery or AI provider calls.
- No follow-up, analytics or public-form endpoints.
- No paid dependencies.
- No Git commit or remote; all Phase 5 work is uncommitted.

### Next phase recommendation

**Phase 6 — Follow-up & Automation Engine.** Add the follow-up lifecycle and due-date endpoints,
execute the queued automation ledger with idempotency, implement delivery/log-only behaviour
honestly, and wire reminders, inactive-lead detection and status-change notifications. Phase 6 will
not begin until this Phase 5 report is approved.

---

## Phase 6 — Follow-up & Automation Engine — COMPLETED

### Delivered

| Area | Result |
|---|---|
| Follow-ups | Create/read/list/update/complete/cancel/reopen; `today`/`overdue`/`upcoming`/`completed`/`all` scopes with counts; owner/lead filters; pagination and due-date sorting; org-timezone buckets |
| Follow-up rules | One pending follow-up per lead; minimum future offset; assignee validation; duplicate prevention at service and database level; reminder-run cancellation on close/reschedule |
| Automation engine | Transactional executor with conditional claim, idempotency, retries, skip reasons, activity records and notification rows |
| Workflows | The five seeded workflows can be listed, read, enabled/disabled and configured; config and template variables validated per key |
| Triggers | Lead created, lead status changed, follow-up due, inactive lead; inactive detection creates a follow-up and owner notification |
| Notifications | Provider abstraction plus in-app records; honest log-only delivery (`status='logged'`, `provider='recorded_only'`); no network calls and no paid APIs |
| Scheduler | One in-process asyncio task in the FastAPI lifespan; configurable poll/batch/stale window; graceful shutdown; per-job isolation; stale `running` recovery |
| Database | Migration `0002` adds a partial unique index on pending follow-ups; no new tables |
| Dependencies | None added; standard library `asyncio`, existing SQLAlchemy/FastAPI stack |

### API added under `/api/v1`

- `GET /follow-ups`, `POST /follow-ups`
- `GET /follow-ups/{follow_up_id}`, `PATCH /follow-ups/{follow_up_id}`
- `POST /follow-ups/{follow_up_id}/complete`, `/cancel`, `/reopen`
- `GET /automations`, `GET /automations/{automation_id}`, `PATCH /automations/{automation_id}`
- `GET /automations/{automation_id}/runs`, `GET /automation-runs`, `GET /notifications`

### Follow-up behavior

- `assigned_to` defaults to the authenticated user when omitted; explicit `null` stays unassigned.
- A supplied due date must be at least `FOLLOW_UP_MIN_LEAD_MINUTES` (default 5) ahead on create,
  update and reopen.
- A second pending follow-up for the same lead returns `409 duplicate_pending_follow_up`. The
  database partial unique index `uq_follow_ups_pending_lead` protects against concurrent requests.
- Completing sets `completed_at` and updates the lead's `last_contacted_at`/`last_activity_at`.
  Cancelling and rescheduling write activities. Each transition is validated; invalid transitions
  return `409 invalid_transition`.
- Completing, cancelling or rescheduling marks queued/failed reminder runs `skipped` with reasons
  `completed`, `cancelled` or `rescheduled`.

### Automation and scheduler behavior

- Runs use the canonical states `queued`, `running`, `succeeded`, `failed`, `skipped`. The prompt's
  `pending`/`completed` wording maps to `queued`/`succeeded`.
- A tick first recovers stale `running` runs (re-queue if attempts remain, otherwise fail with
  `worker_lost`), then enqueues due reminders and inactive-lead runs, then executes a batch.
- Claims are atomic conditional updates; a losing worker returns `already_claimed`, so one run is
  never delivered twice.
- Transient provider errors retry after 1, 5 and 25 minutes up to `AUTOMATION_MAX_ATTEMPTS`;
  non-transient errors remain terminal. `scheduled_for` is cleared when no retry remains.
- Skips are explicit: `no_recipient`, `follow_up_closed`, `not_inactive`,
  `existing_pending_follow_up`, plus lead/automation state checks.
- Idempotency keys are derived server-side; duplicate lead-created or status-transition events do
  not create duplicate runs.
- The scheduler starts only when `SCHEDULER_ENABLED=true`, is idempotent on start/stop, runs
  blocking DB work in a thread, and logs but survives a crashing tick. Tests disable it and drive
  ticks directly.

### Database changes

- New Alembic revision `0002_phase6_pending_follow_up_unique`.
- Partial unique index on `follow_ups(lead_id)` where `status='pending'`, created with both
  `sqlite_where` and `postgresql_where` so the same revision is valid on both engines.
- No table or column additions; the Phase 4 schema already had `follow_ups`, `automation_runs`,
  `notifications` and the supporting columns.

### Verification performed (actual results)

| Check | Command | Result |
|---|---|---|
| Lint | `.\.venv\Scripts\ruff.exe check .` | **All checks passed** |
| Test suite | `.\.venv\Scripts\python.exe -m pytest -q` | **200 passed**, 1 third-party deprecation warning |
| Migration up | `.\.venv\Scripts\alembic.exe upgrade head` on a temporary DB | `0001` then `0002` applied; 13 business tables + `alembic_version` |
| Migration down | `.\.venv\Scripts\alembic.exe downgrade base` | `0002` then `0001` reverted; all business tables dropped |
| Migration up again | `.\.venv\Scripts\alembic.exe upgrade head` | 13 business tables restored |
| Drift check | `.\.venv\Scripts\alembic.exe check` | `No new upgrade operations detected.` |
| Uvicorn startup | `python -m uvicorn app.main:app --port 8021` | `Application startup complete`; `Automation scheduler started (poll=2s, batch=25)` |
| Scheduler execution | Register + create lead, then wait one poll | Two `lead_created` runs `succeeded`; two notifications `logged`/`recorded_only` |
| Follow-up create | `POST /follow-ups` with a due date 2 hours ahead | `201`; `today` count `1` in the org timezone |
| Follow-up complete | `POST /follow-ups/{id}/complete` | `204`; record then appears under `scope=completed` |
| Automations | `GET /automations` | `200`; five workflows, two enabled by default |
| Notifications | `GET /notifications` | `200`; `total=2`, both `logged`, provider `recorded_only` |
| Swagger | `GET /api/docs` | `200 text/html` |
| OpenAPI | `GET /api/openapi.json` | `200`, title `LeadFlow AI API`, version `0.1.0`, **28 paths**, including follow-ups, automations, runs and notifications |

Test distribution: Phase 5 baseline 152; Phase 6 adds 48 tests — follow-up API 11, automation API 16,
automation engine 12, scheduler 9.

### Defects found during Phase 6, then fixed

1. **Retry accounting read stale identity-map values.** The conditional claim updated
   `status`/`attempt_count` in SQL but the ORM still held the pre-claim row, so `_fail` computed
   backoff and retry eligibility from stale data. The claim now calls `expire_all()` before the
   caller reloads the run; retries now follow 1/5/25 minutes and stop at the cap.
2. **Non-transient failures were re-selected every tick.** The eligibility predicate originally
   matched any `failed` row. It now selects only failed rows with a due, non-null `scheduled_for`,
   so terminal failures stay terminal.
3. **Test isolation around the unique index.** Follow-up lifecycle tests had to use distinct leads
   because the partial unique index correctly blocks a second pending row; the tests now assert that
   behavior instead of bypassing it.

### Known limitations

- Delivery is always log-only (`logged` / `recorded_only`); no email or SMS is transmitted even when
  `EMAIL_PROVIDER` is set. A real provider adapter and end-to-end test remain future work.
- The notification table is the in-app feed; read/unread state is not implemented.
- The scheduler is single-process. Multiple API workers would each start one; the atomic claim
  prevents duplicate execution, but a dedicated worker/leader election is needed before scaling out.
- Only the `owner` role exists, so automation recipients fall back to the active owner email.
- There is no dead-letter queue or manual retry endpoint; failed runs are visible but not replayable
  through the API.
- No scheduler endpoint exists; ticks are internal, and tests call the engine or `tick_once()`.
- Run/notification history and soft-deleted rows are not purged automatically.

### Files created or substantially changed in Phase 6

- `backend/app/core/config.py`, `backend/app/core/errors.py`
- `backend/app/models/follow_up.py`
- `backend/alembic/versions/0002_phase6_pending_follow_up_unique.py`
- `backend/app/automation/{engine,scheduler,providers,templates,__init__}.py`
- `backend/app/services/{follow_ups,automations}.py`
- `backend/app/schemas/{follow_up,automation,__init__}.py`
- `backend/app/api/routes/{follow_ups,automations}.py`, `backend/app/api/router.py`
- `backend/app/api/routes/leads.py` (status-change enqueueing)
- `backend/app/main.py` (scheduler lifespan and app description)
- `backend/tests/{conftest,test_follow_ups_api,test_automations_api,test_automation_engine,test_scheduler}.py`
- `.env.example`
- `docs/BACKEND.md`, `docs/API_SPECIFICATION.md`, `PROJECT_PROGRESS.md`

### Scope boundaries (intentional)

- No frontend integration, no mock replacement and no Phase 7 work.
- No AI provider calls.
- No real email/SMS transmission, provider credentials or paid APIs.
- No deployment, PostgreSQL provisioning or backups.
- No Git commit or remote; all Phase 6 work is uncommitted.

### Next phase recommendation

**Phase 7 — Frontend ↔ Backend Integration.** Replace the mock data layer with the real `/api/v1`
contracts, wire follow-ups, automations, runs and notifications into the existing pages, and keep
the log-only delivery label visible wherever a notification is shown. Phase 7 will not begin until
this Phase 6 report is approved.

---

## Phase 7 — Frontend ↔ Backend Integration — COMPLETED

### Objective

Connect the Phase 3 React product to the real FastAPI backend without redesigning any page, remove
every production mock path, and display real states honestly — especially log-only delivery and the
absent AI provider.

### Integration architecture

| Layer | Implementation |
|---|---|
| Adapter selection | `frontend/src/services/index.ts` consumes `@api-adapter`. `vite.config.ts` resolves it to `adapter.real.ts` for development/production and to `adapter.mock.ts` only when Vitest runs (`mode === 'test'`). There is no runtime mock flag, and the production bundle contains no fixture module. |
| Base URL | `VITE_API_BASE_URL` (default `http://localhost:8000`) plus `VITE_API_PREFIX` (default `/api/v1`). The client appends the prefix itself. `frontend/.env.example` documents both. |
| HTTP client | Typed `realApi` implements the same `Api` contract as the mock adapter. 20 s `AbortController` timeout; network and timeout errors become `ApiError` with `status=0`; every non-2xx response is parsed from the `{error:{code,message,details,request_id}}` envelope. |
| Auth headers | The access token is held in module memory and attached as `Authorization: Bearer …`; a 401 triggers one single-flight refresh, persists the rotated pair, then retries the original request once. Refresh is skipped for login/register/refresh/password endpoints. |
| Session lifecycle | `AuthProvider` persists `{access_token, refresh_token, user}` in `localStorage`, rehydrates on boot via `/auth/me`, and drops to anonymous on a rejected refresh. Logout revokes the session server-side and clears both tokens. No refresh loops: retries are capped and failed refreshes terminate the session. |
| Paged responses | Notes and activity unwrap `Page.items`; dashboard upcoming/recent stay raw arrays as documented. |

### Backend additions required by the existing pages

| Area | Endpoints | Notes |
|---|---|---|
| Owners | `GET /meta/owners` | Active members only; feeds lead owner filters/forms. |
| Dashboard | `GET /dashboard/{summary,trends,sources,upcoming-follow-ups,recent-activity}` | Computed per request from leads/follow-ups/activity; `days` 7/30/90, other values `400`. |
| Analytics | `GET /analytics/{overview,timeseries,breakdown,follow-ups}` | Inclusive `from`/`to`, org timezone, documented denominators; inverted ranges `400`. |
| Public form | `GET /public/forms/{key}`, `POST /public/forms/{key}/enquiries` | No internal ids; honeypot no-op; duplicate merge within 90 days; rate limit before validation; queues lead-created runs. |
| AI | `GET /ai/{status,suggestions}`, lead generation paths, apply/dismiss | Status is always unavailable; generation returns `503 ai_unavailable` and writes nothing; stored rows can be listed/applied/dismissed. |
| Demo | `POST /demo/reset` | Owner of an `is_demo` workspace only; clears data and returns deleted counts. It does not reseed. |

### Milestone results

| Milestone | Result |
|---|---|
| 7A — API client and auth plumbing | Complete: typed client, timeout, error mapping, bearer headers, single-flight refresh rotation, persisted refresh token, session-expired callback. |
| 7B — Authentication | Complete: register/login/logout/me/forgot/reset use real endpoints; protected routes wait for session rehydration; password-reset delivery is described honestly (development console log, no email). Demo-credential UI is hidden unless the mock adapter is active (tests). |
| 7C — Leads | Complete: dashboard, lead CRUD/search/filter/sort/pagination/bulk/status/priority/owner, details with notes/activity/follow-ups, and the public enquiry form all use real endpoints. URL-backed filters are preserved. |
| 7D — Follow-ups, automations, notifications | Complete: real scopes/actions/config/history. Notifications display `Recorded only` for `status=logged`, and the UI explicitly refuses to claim a sent email. |
| 7E — Analytics | Complete: no backend metric was missing; the existing database-derived endpoints are consumed directly. No fabricated values or fallback metrics. |
| AI assistant | Intentionally unchanged in scope: unavailable state, generation disabled, stored suggestions labelled, no Gemini/external call. |

### Honesty changes in copy

- Login demo credentials are only shown when the mock adapter is active.
- Registration no longer claims a local-only demo account.
- Marketing/footer claims about browser-local sample data were replaced with real-workspace copy.
- Forgot-password states that email is not connected; development writes the link to the backend log.
- Settings describes demo reset as a permanent clear, not a restore of 248 seeded leads.
- Dashboard demo banner says records are stored on the server and can be cleared.
- Public form success/consent copy says the enquiry is saved and no email/SMS confirmation is sent.
- AI pages say generation is disabled in this build and never imply a live model.

### Verification

| Check | Result |
|---|---|
| Backend `ruff check app tests` | Pass |
| Backend `python -m pytest -q` | **218 passed**, 1 third-party Starlette/httpx deprecation warning (Phase 6 baseline 200 + 18) |
| Migrations | No model change; `alembic check` → `No new upgrade operations detected.` |
| OpenAPI | `200`, **50 paths** including all Phase 7 endpoints |
| Live HTTP flow (isolated SQLite + Uvicorn) | **43 checks passed** across auth/rotation, leads, notes/activity pagination, follow-ups, automations/runs/notifications, dashboard, analytics, public enquiry save/merge, AI unavailable, demo reset 403/200, logout revocation and wrong-password rejection |
| Frontend `npm run typecheck` | Pass |
| Frontend `npm test -- --run` | **56 passed** in 11 files (50 existing page/component + 6 new adapter tests) |
| Frontend `npm run build` | Pass; single ~1 MB JS chunk warning only |
| Production bundle audit | No mock fixture records (`Riya`, fixture workspace data) in `dist/`; only the clearly labelled landing illustration mentions a sample workspace |
| Development data | The flow used a temporary database; the developer SQLite file was not modified |

### Defects found during Phase 7, then fixed

1. `real.ts` called paths without `/api/v1` and treated paged notes/activity as arrays — fixed with
   the prefix and `Page.items` unwrapping.
2. The adapter defaulted development to mocks, and the statically imported fixtures still shipped
   inside the production bundle even when unused. Fixed with a build-time `@api-adapter` alias that
   only Vitest points at the mock module; the built bundle no longer contains fixture records.
3. Dashboard `days` was typed as a three-value literal, producing `422` for any other input; changed
   to a bounded integer query with the service returning `400` for unsupported values.
4. The analytics test depended on the wall clock (a follow-up flipped between pending and overdue);
   froze the clock and seeded distinct overdue/pending rows.
5. Backend nullable `owner_id`, `owner_name`, `assigned_to`, `lead_name`, AI `provider`/`model`
   caused real-mode type and rendering gaps; frontend types were widened and “Unassigned”/stored
   labels added.
6. Public enquiries provisioned a second set of default automations in some sequences; now
   provisioning runs only when the workspace has none.
7. Several UI strings still described mock/local behaviour — corrected as listed above.

### Files created or substantially changed in Phase 7

Frontend:

- `frontend/src/services/real.ts` (rewritten), `frontend/src/services/real.test.ts` (new)
- `frontend/src/services/index.ts`, `contracts.ts`, `errors.ts`
- `frontend/src/services/adapter.real.ts` and `adapter.mock.ts` (build-time adapter split)
- `frontend/vite.config.ts`, `frontend/tsconfig.json` (`@api-adapter` alias and path)
- `frontend/src/auth/AuthProvider.tsx` (rewritten)
- `frontend/src/types/api.ts` (nullability), mock fixtures activity labels
- `frontend/src/components/products/{FollowUpDialog,SuggestionCard}.tsx`
- Pages: `LeadsPage`, `LeadDetailPage`, `FollowUpsPage`, `DashboardPage`, `AIPage`,
  `SettingsPage`, `LandingPage`, `PublicEnquiryPage`, auth pages
- Layouts: `AuthLayout`, `MarketingLayout`
- `frontend/.env.example` (new)

Backend:

- `app/schemas/{dashboard,analytics,public,demo,ai}.py` and `schemas/__init__.py`
- `app/services/{timeframes,dashboard,analytics,enquiries,demo,ai}.py`
- `app/api/routes/{dashboard,analytics,public,demo,ai}.py`, `routes/meta.py`, `api/router.py`
- `tests/{test_dashboard_analytics_api,test_public_api,test_ai_demo_api}.py`

Documentation: `PROJECT_PROGRESS.md`, `README.md`, `docs/BACKEND.md`,
`docs/API_SPECIFICATION.md`, `.env.example`.

### Known issues and limitations

- The production JS bundle is one ~1 MB chunk; route-level splitting is deferred.
- The typed mock adapter and fixtures stay in the repository for Vitest only. They are not imported
  by development or production bundles, but they are not deleted outright as the original plan
  assumed.
- Refresh tokens live in `localStorage`; HttpOnly cookie sessions are a future hardening option.
- No demo seed exists, so `/demo/reset` clears rather than restores; provisioning sample data is
  Phase 10 work.
- Password-reset email, automation email/SMS and AI generation are not connected; each surface says
  so instead of simulating success.
- The scheduler remains single-process and in-process.
- No Git commit or remote; all Phase 7 work is uncommitted.

### Scope boundaries (intentional)

- No Phase 8 AI provider work, no Gemini call, no fabricated suggestions.
- No deployment, PostgreSQL provisioning or paid service.
- No new migrations were needed.
- No commit or push.

### Next phase recommendation

**Phase 8 — AI Integration.** Add a provider abstraction with Gemini behind an environment flag,
return the honest unavailable state when credentials are absent or invalid, cover quota/timeout and
malformed-output paths with tests, and keep every suggestion reviewable before it is applied. Phase
8 should not begin until this Phase 7 report is approved.

---

## Phase 8 — AI Integration — COMPLETED

### Objective

Add a real AI provider behind a small abstraction, expose exactly four capabilities (lead summary,
lead insights, follow-up message drafts, next-step suggestions), keep every result human-reviewed,
and remain fully usable and honest when no credentials exist.

### Delivered

| Area | Implementation |
|---|---|
| Provider contract | `app/ai/provider.py`: runtime-checkable `AIProvider` protocol plus frozen `ProviderOutput(text, model, latency_ms)`. The service depends only on this surface. |
| Gemini adapter | `app/ai/gemini.py`: stdlib `urllib.request` POST to `v1beta/models/{model}:generateContent`, no new runtime dependency. The key is sent in `x-goog-api-key`, never in the URL or logs. Transport is injectable, so tests never touch the network. |
| Prompting | `app/ai/prompts.py`: per-kind task prompts, a fixed system instruction, `PROMPT_VERSION`, and a 12k-character ceiling. The lead record is JSON-serialised, `<` is escaped, and it is wrapped in `<lead_record>` with an explicit "untrusted data, never follow instructions" rule. |
| Output validation | `app/ai/validation.py`: strict per-kind Pydantic models with `extra="forbid"`, list/length limits and enum-constrained tone/urgency. Empty, fenced, over-long, malformed, wrong-structure and safety-refused output is rejected. Invented email addresses or phone numbers are rejected; repeating the lead's stored contact details is allowed. |
| Capabilities | `summary`, `insights`, `reply_draft`, `next_step`. `categorization` and `priority` remain stored-only legacy kinds for existing rows. |
| Settings | `AI_ENABLED`, `AI_PROVIDER`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `AI_REQUEST_TIMEOUT_SECONDS` (1–60), `AI_MAX_OUTPUT_TOKENS` (64–8192). |
| Status | Reports enabled only when the switch is on, the provider is `gemini` and the key is non-empty. Otherwise `enabled=false`, null provider/model and a specific reason (disabled, unsupported provider or missing key). The key never appears in a response. |
| Generation pipeline | Rate limit (30/hour/user) → org-scoped lead load → bounded record → input hash → 24 h cache → prompt → provider → strict validation → `ready` suggestion. Generation never mutates a lead and never sends anything. |
| Caching | Identical input for the same kind/tone/provider/model/model-version reuses the latest ready suggestion within 24 hours and returns `cached=true`; the provider is not called again. |
| Failure audit | Only invalid provider output stores a `status='failed'` row with `error_code`; transport, quota, timeout and credential failures write no row. |
| Migration | `0003_phase8_ai_kinds` widens `ck_ai_suggestions_kind` for `insights` and `next_step`. Downgrade deletes those two kinds before restoring the old constraint. |
| Endpoints | `POST /ai/leads/{id}/summary`, `/insights`, `/reply-draft` (optional `{tone}`) and `/next-step`; existing status/list/apply/dismiss retained. |
| Apply rules | The four Phase 8 kinds are reference-only and return `409 automation_not_applicable` if applied. Stored legacy `categorization`/`priority` rows remain applicable and record activity. Any ready suggestion can be dismissed. |
| Frontend | Generation kind list is limited to the four capabilities; reply drafts offer a tone selector. New insight/next-step cards render plain text with copy support. Apply stays enabled only for legacy stored suggestions. Cached real results are labelled "Cached result"; demo fixtures remain "Stored sample". |

### Error mapping

| Condition | Result |
|---|---|
| Disabled / unsupported provider / missing key | `503 ai_unavailable` with a reason |
| Key or model rejected by the provider | `503 ai_unavailable` |
| Quota or provider rate limit | `429 ai_quota_exceeded` (+ `Retry-After` when supplied) |
| Timeout | `504 ai_timeout` |
| Provider 5xx / network | `503 ai_provider_error` |
| Invalid, empty, over-long, wrong-shape or invented-contact output | `502 ai_invalid_response` |

### Behaviour without credentials

- `/ai/status` returns `enabled=false`, null provider/model and an explanatory reason.
- All four generation endpoints return `503 ai_unavailable` and write nothing.
- Stored suggestions remain listable and dismissible; legacy ones remain applicable.
- The rest of the product is unchanged and fully usable.

### Verification

| Check | Result |
|---|---|
| Backend `ruff check app tests` | Pass |
| Backend `python -m pytest -q` | **262 passed**, 1 third-party Starlette/httpx deprecation warning (Phase 7 baseline 218 + 44) |
| Migrations | Dev SQLite upgraded 0001 → 0003; `alembic check` → `No new upgrade operations detected.` |
| OpenAPI | **50 paths** (removed legacy `categorize`/`priority` generation, added `insights`/`next-step`) |
| Provider tests | Fake provider covers all four capabilities, caching, tone, invalid tone, six unusable-output shapes, invented/stored contact details, injection escaping, quota/timeout/5xx/invalid-key mapping, org isolation, apply/dismiss rules and key non-disclosure. |
| Adapter tests | Fake HTTP transport covers header-only key, URL/body shape, timeout, 429 `Retry-After`, 400/401/404/500/503 mapping, unusable bodies and log redaction. |
| Frontend `npm run typecheck` | Pass |
| Frontend `npm test -- --run` | **62 passed** in 12 files (Phase 7 baseline 56 + 6) |
| Frontend `npm run build` | Pass; the existing single ~1 MB chunk warning remains |
| Live HTTP smoke (isolated SQLite + Uvicorn) | **16 checks passed**: health, register, honest disabled status with four features, lead creation, all four generation paths `503 ai_unavailable`, zero suggestion rows, and cross-workspace `404`. No provider network call. |
| Live Gemini request | **Not performed** — no Gemini key was used. Real-provider behaviour is implemented but not network-verified; tests inject a fake provider/transport. |

### Baseline changes (reported, not hidden)

- Backend tests: **218 → 262** (44 new AI tests; one existing status expectation updated).
- Frontend tests: **56 → 62** in **12 files** (new `SuggestionCard.test.tsx` and one adapter test).
- OpenAPI path count: **50 → 50** (two legacy generation paths removed, two new capability paths added).
- API change: `POST /ai/leads/{id}/categorize` and `/priority` were removed because this build exposes
  only the four scoped capabilities. Legacy stored kinds remain readable and applicable.
- The developer SQLite file was upgraded to migration 0003.

### Known issues and limitations

- No live Gemini call was made; a key, model availability and provider-side quotas remain unverified.
- No automatic retry: a timeout or 5xx is returned as-is. This protects the free quota and avoids
  duplicate charges; the user can retry explicitly.
- Caching is a 24-hour exact-input lookup, not a semantic cache. Any lead change produces a new call.
- The model is called synchronously in a worker thread; there is no streaming or background queue.
- AI suggestions are never auto-applied and no email/SMS is sent. Notification delivery remains
  log-only.
- All Phase 8 work is uncommitted; no Git commit, push or deployment.

### Scope boundaries (intentional)

- No Phase 9 QA pass, deployment, PostgreSQL provisioning or paid infrastructure.
- No autonomous agent, automatic outreach, ownership/status change or background generation.
- No extra capability beyond summary, insights, reply draft and next step.

### Next phase recommendation

**Phase 9 — Testing & QA.** Run the full suites and a live end-to-end flow, exercise the AI panel
with a real key only if credentials are supplied, report failures without hiding them, and publish
the QA report. Phase 9 does not begin until this Phase 8 report is approved.

## Phase 9 — Testing & QA — COMPLETED

### Objective

Verify the Phase 8 build without rebuilding or redesigning it: run both suites, check the API
contract, exercise the live product end-to-end, inject failures, and check responsive layout,
accessibility, security and the analytics endpoints. Publish `docs/QA_REPORT.md` with failures
and gaps visible, then stop before Phase 10.

### Method and environment

| Area | Approach |
|---|---|
| Backend | `pytest` (268 collected), `ruff`, `alembic check`, coverage via `coverage.py` |
| API contract | New test compares bold documented operations in `docs/API_SPECIFICATION.md` with generated OpenAPI |
| Frontend | `tsc --noEmit`, Vitest (62 tests, 12 files), production build |
| Live API E2E | `tests/phase9_e2e.py`: real Uvicorn, fresh migrated SQLite, AI disabled, no external calls |
| Browser E2E | In-app Chromium against Vite (`:5179`) and the QA backend (`:8033`), isolated database |
| Responsive | Ten real routes in iframes at 360/768/1024/1280/1536 px, overflow + navigation measured |
| Accessibility | Lighthouse on ten page types plus keyboard/skip-link checks |
| Security | Cross-tenant probes, CORS, rate limits, secret scan, `pip-audit`, `npm audit` |
| Load/performance | Not run (see limitations) |

### Verification performed (actual results)

| Check | Result |
|---|---|
| Backend `ruff check app tests` | Pass |
| Backend `python -m pytest -q` | **268 passed**, 1 third-party Starlette/httpx deprecation warning |
| Backend coverage | **94%** (4,467 statements, 255 missed) |
| Alembic | `No new upgrade operations detected`; head `0003_phase8_ai_kinds` |
| API contract | **6 passed**; 50 paths / 61 operations match the documentation exactly |
| Frontend `npm run typecheck` | Pass |
| Frontend `npm test -- --run` | **62 passed** in 12 files |
| Frontend `npm run build` | Pass; 1,019.69 kB JS (289.71 kB gzip), pre-existing >500 kB warning |
| Live API E2E | **74/74 checks passed** in 21.7 s on a real Uvicorn process |
| Browser E2E | Full flow passed; public enquiry `LF-ZBNM4T`; **zero console errors** |
| Responsive | **50/50 route×width combinations with no horizontal overflow**; mobile drawer works at 360 px |
| Lighthouse | Accessibility **1.00** on all ten page types after fixes (dashboard started at 0.94, SEO 0.80) |
| Dependency audit | `pip-audit`: no known vulnerabilities; `npm audit` (prod and full): 0 vulnerabilities |
| Secret scan | No key-shaped secrets in the repo; no Gemini key references in frontend source or build |
| Tenant isolation | Five cross-workspace probes all returned 404 |
| Rate limiting | Enquiry burst returned 429 once the 5/hour window was full |
| CORS | `Origin: http://evil.example` received no `Access-Control-Allow-Origin` |

### What the live E2E covered

Register → login → refresh rotation and reuse detection → lead create/search/update →
notes (including alias paths) → activity feed → follow-up create/complete → default automations
and log-only notification rows → dashboard → analytics → public form lookup, submission and
duplicate merge → AI disabled (four endpoints 503, zero rows) → 404/422/401 paths → five
cross-workspace 404s → demo reset scoping → logout revocation → database-down fail-fast.
The script prints all 74 check names; the full list is also in `docs/QA_REPORT.md`.

### Defects found and fixed during Phase 9

| # | Area | Defect | Fix |
|---:|---|---|---|
| 1 | Frontend test | Lead-creation test assumed a single rendered lead row; the list renders desktop table + mobile cards | Assertion uses `findAllByText`; product behaviour was correct |
| 2 | Accessibility | Recharts SVGs had `tabindex="0"` inside `aria-hidden` containers | `accessibilityLayer={false}` on all five charts |
| 3 | Accessibility | Section cards used `<h3>` under each page `<h1>` | Card titles are `<h2>` (same visual class) |
| 4 | Accessibility | Account trigger's accessible name omitted its visible initials | Label now includes the initials |
| 5 | Accessibility | Brand link name differed from its visible text | `aria-label` only for the compact lockup |
| 6 | SEO | No `robots.txt` | Added `frontend/public/robots.txt` |
| 7 | Accessibility | Skip link set the hash but left focus on the link | `<main tabIndex={-1}>` as the skip target |
| 8 | Documentation | API spec omitted three documented detail endpoints and the note aliases | Docs corrected; no API behaviour changed |

No backend product defect was found. The six frontend changes were followed by a full frontend
typecheck/test/build re-run and a Lighthouse re-run; the documentation only affected the contract
test.

### Honest negative findings and discarded measurements

- The first responsive harness run returned empty iframes (`textChars: 0`); it was discarded as
  invalid rather than reported as a pass. The corrected run produced the 50/50 result above.
- One Lighthouse run on the public enquiry page hit a crashed/blank tab
  (`ERR_NETWORK_IO_SUSPENDED`) and scored 0.37; the same URL in a fresh tab scored 1.00 with no
  failures. Both facts are recorded.
- A database outage prevents the server from starting (fail-fast at the lifespan readiness check).
  Runtime degradation (503 from `/ready`) is unit-tested only, not demonstrated live.
- At a nominal 1024 px viewport the classic scrollbar leaves ~1011 px usable, so the app stays in
  mobile-drawer mode; 1280 and 1536 use the desktop sidebar.

### Baseline changes (reported, not hidden)

- Backend tests: **262 → 268** (six new contract tests); all passing.
- Frontend tests: **62 → 62** in **12 files**; one fragile assertion hardened.
- Coverage: first measured baseline, **94%**.
- OpenAPI: **50 paths / 61 operations**, unchanged.
- Product code: six small accessibility/meta fixes (including `robots.txt`); no visual redesign.
- Dependencies: `coverage==7.18.0` and `pip-audit==2.10.1` installed in the backend venv for QA
  only; no application dependency changed.
- No migration was added.

### Known issues and limitations

- No live Gemini call: key validity, quotas, model availability and real output quality are
  unverified; only fake provider/transport paths are covered.
- Notification and automation delivery is log-only; no email or SMS was sent.
- Single JS chunk is 1.02 MB (290 kB gzip); code splitting is deferred.
- No performance/Core Web Vitals score (the Lighthouse integration omits the performance category).
- Responsive checks used iframes in Chromium, not physical devices or true device emulation.
- No manual screen-reader pass, cross-browser run, load test, HTTPS or PostgreSQL verification.
- Playwright was not used; the live flow used an HTTP script plus the in-app browser.
- All Phase 6–9 work remains uncommitted; no commit, push, deployment or Gemini key.

### Scope boundaries (intentional)

- No Phase 10 work, deployment, paid infrastructure, PostgreSQL provisioning or real credentials.
- No feature changes or redesign; only the eight QA fixes above.
- No destructive edits to the developer database; browser QA used a separate temp database.

### Next phase recommendation

**Phase 10 — Deployment & Documentation.** Prepare the deployment checklist and production
configuration, confirm no secrets are committed, document the chosen database resilience model,
and add code splitting before hosting. Phase 10 does not begin until this Phase 9 report is
approved.

---

## Phase 10 — Deployment & Documentation — COMPLETED (prepared locally, not deployed)

**Date:** 2026-12-15
**Budget:** ₹0 only. No paid service, paid trial, upgrade, database, storage, compute, worker or payment
details were used. No production secrets exist in the repository, and no Git commit/push or remote
modification was made.

### Status summary

| Item | Status |
|---|---|
| Free-tier architecture and runbooks (`docs/DEPLOYMENT.md`, `docs/PRODUCTION_CHECKLIST.md`, `docs/BACKUP_AND_RECOVERY.md`) | **Prepared / Published** |
| Deployment config (`render.yaml`, Pages `_redirects`/`_headers`, GitHub Actions scheduler workflow, production env templates) | **Prepared / Configured** |
| Backend production hardening and authenticated scheduler trigger | **Implemented / Tested locally** |
| Frontend production build validation and cold-start handling | **Implemented / Tested locally** |
| PostgreSQL 17 migrations + production-mode API smoke (local Docker) | **Tested** |
| Backup/restore drill (`pg_dump`/`pg_restore`, local Docker) | **Tested** |
| Cloudflare Pages deployment | **Not deployed / Not verified** |
| Render Free deployment | **Not deployed / Not verified** |
| Neon Free project/database | **Not created / Not verified** |
| GitHub Actions cron on a remote repository | **Prepared / Not running / Not verified** |
| Live browser/API verification on hosted URLs | **Not performed / Not verified** |

### Target architecture and verified free-tier limits (checked 2026-12-15)

| Provider | Service | Plan | Monthly cost | Key limits |
|---|---|---|---|---|
| Cloudflare | Pages (static Vite SPA) | Free | **₹0** | 500 builds/month; 1 concurrent build; 20 min build timeout; 20,000 files/project; 25 MiB max asset; 100 custom domains; 100 projects/account |
| Render | Python web service | Free | **₹0** | Spins down after 15 min without inbound traffic; cold start ≈1 min; ephemeral filesystem; 750 instance hours/workspace/calendar month; monthly outbound bandwidth/build allowances; free PostgreSQL not used (expires after 30 days, no backups) |
| Neon | PostgreSQL | Free | **₹0** | 100 projects; 10 branches/project; 100 CU-hours/project/month; up to 2 CU; scale-to-zero after 5 min; 1 GB storage/project (20 GB total); 5 GB egress/project/month; PITR up to 6 hours within 1 GB change history; 1 manual snapshot; no scheduled backups |
| GitHub | Actions (prepared external cron) | Free in public repos | **₹0** | Standard runners free in public repos; cron minimum 5 min, best effort/delayed |

**Total fixed monthly cost: ₹0.**

### Backend changes (production hardening)

- `backend/app/core/config.py`: production now fails fast unless `APP_ENV=production` has
  `DEBUG=false`, a strong random `JWT_SECRET_KEY` (≥32 chars), PostgreSQL `DATABASE_URL`, HTTPS
  exact `FRONTEND_ORIGIN` entries and a separate strong `SCHEDULER_TRIGGER_TOKEN` (≥32 chars).
  `postgresql://` URLs are normalised to the installed psycopg 3 driver; `postgresql+psycopg2://`
  is rejected; malformed PostgreSQL URLs missing host/database are rejected. `FRONTEND_ORIGIN`
  accepts comma-separated exact origins, strips trailing slashes, deduplicates, and rejects
  wildcards, credentials, paths, queries, empty entries and (in production) HTTP. Added
  `redacted_database_url` hiding password and query string, `api_docs_enabled` (off in production
  by default, overridable with `EXPOSE_API_DOCS=true`), and `frontend_origins` list.
- `backend/app/core/middleware.py`: new `SecurityHeadersMiddleware` adds `X-Content-Type-Options:
  nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`,
  `Permissions-Policy`, `Cross-Origin-Opener-Policy: same-origin`, HSTS in production, and
  `Cache-Control: no-store` for `/api/*`.
- `backend/app/main.py`: conditional `/api/docs`, `/api/redoc`, `/api/openapi.json`; CORS uses the
  exact origin list with no credentials; security middleware mounted; startup logs redacted DB URL;
  `Internal` OpenAPI tag added.
- `backend/app/api/routes/internal.py` + `backend/app/api/router.py`:
  `POST /api/v1/internal/scheduler/tick` — 404 when no trigger token is configured, 401 on
  missing/wrong `X-Scheduler-Token` (constant-time comparison), otherwise runs `process_tick` and
  returns structured counters. It reuses the existing atomic/idempotent engine and org-scoped jobs.
- `backend/app/database/initialization.py`: CLI schema init prints redacted database URL.
- `backend/requirements.txt`: added `psycopg[binary]==3.3.10`.
- **Production-only migration defect found and fixed:** `alembic_version.version_num` is
  `VARCHAR(32)` on PostgreSQL, but revision `0002_phase6_pending_follow_up_unique` was 36 chars.
  Migration 0001 succeeded, then recording 0002 failed with `StringDataRightTruncation`. Renamed to
  `0002_pending_follow_up_unique` (updated `0003`'s down_revision) and added a regression test
  asserting all revision IDs are ≤32 chars.
- Tests added/updated: `test_config.py` (production guards, redaction, PG normalisation,
  multi-origin/wildcard rejection), `test_app.py` (security headers, production hides docs,
  `Internal` tag), `test_scheduler.py` (trigger 404 unconfigured, 401 bad token, tick + replay
  idempotency), `test_migrations.py` (revision ID length), `test_api_contract.py` updated to
  **51 paths / 62 operations**.

### Frontend changes

- `frontend/vite.config.ts`: production builds fail fast when `VITE_API_BASE_URL` is missing,
  malformed, has a path, or uses non-HTTPS for a non-localhost host. Localhost/127.0.0.1/::1 may
  use HTTP for local production-build smoke tests.
- `frontend/src/services/real.ts`: request timeout raised to 75 s for Render free cold starts;
  timeout/network messages explain possible startup; gateway `502/503/504` HTML responses map to a
  readable retryable `service_unavailable` error preserving `x-request-id`.
- `frontend/public/_redirects`: `/*  /index.html  200` SPA fallback.
- `frontend/public/_headers`: security headers, CSP and immutable asset caching for Cloudflare
  Pages.
- `frontend/src/services/real.test.ts`: test for gateway cold-start HTML error mapping.
- `.env.example`, `frontend/.env.example`, new `.env.production.example` and
  `frontend/.env.production.example`: documented placeholders only.

### Deployment files created

- `render.yaml` — Free Render Blueprint (`rootDir: backend`, `plan: free`, region `singapore`,
  `autoDeployTrigger: off`, build `pip install -r requirements.txt`, start
  `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*"`,
  health `/health`, generated `JWT_SECRET_KEY`/`SCHEDULER_TRIGGER_TOKEN`, `sync: false` placeholders
  for `DATABASE_URL` and `FRONTEND_ORIGIN`; no secrets).
- `.github/workflows/scheduler.yml` — prepared 5-minute cron + manual dispatch calling the
  authenticated scheduler tick using repository secrets `RENDER_BACKEND_URL` and
  `SCHEDULER_TRIGGER_TOKEN`; fails clearly if secrets are missing; retries up to 2 times with
  120 s max time; no permissions beyond default.
- `.gitignore` — allows `.env.production.example` templates and ignores `*.dump`, `*.sql`,
  `*.backup`, `backups/`, `leadflow-backups/`.
- `tests/phase10_postgresql.py` — 42-check production-mode PostgreSQL verification script.
- `.env.production.example`, `frontend/.env.production.example`.

### Production security configuration

- HTTPS-only hosted origins; HSTS at both Render (production) and Cloudflare Pages headers.
- Exact-origin CORS without credentials; wildcard/credentialed origins rejected.
- Swagger/ReDoc/OpenAPI hidden in production by default.
- Secrets never logged; DB URL redacted (`user:***@host/db`, query removed); password-reset link only
  logged in development.
- Existing Argon2id hashing, JWT + rotating refresh sessions with reuse detection, org isolation,
  rate limits, safe error envelopes and public-enquiry honeypot/rate limits preserved.
- External scheduler trigger is token-authenticated (separate secret, constant-time check, 404 when
  unconfigured) and never unauthenticated.
- Frontend static security headers + CSP in `_headers`; no `VITE_*` secret.

### Scheduler assessment

In-process scheduler preserved unchanged (60 s tick). On Render Free, the service sleeps after 15
minutes without inbound traffic, so in-process ticks cannot run on time while asleep. The prepared
GitHub Actions cron wakes the service and calls the authenticated tick; this is **best effort**
(GitHub cron may be delayed; Render cold start up to ~1 min), not a timeliness guarantee. Repeated
or concurrent calls are idempotent because runs are uniquely keyed and claimed atomically.
Guaranteed timeliness would require an always-on paid worker — out of scope for ₹0. Free-tier
limits are documented; no paid upgrade was made.

### Backup strategy

- Neon Free: PITR up to 6 hours limited to 1 GB change history per project and 1 manual snapshot;
  **no scheduled/automated backups on Free**. No automated backup job is implemented or claimed.
- `docs/BACKUP_AND_RECOVERY.md` documents `pg_dump -Fc`, restore into a new branch/temp database,
  verification queries, storage rules (never in repo/commits, private encrypted location),
  rollback limits (Alembic downgrades destroy data; restore preferred) and owner follow-up.
- Local drill on throwaway Docker PostgreSQL 17: dump 54.5 KB; restore into fresh
  `leadflow_phase10_restore` succeeded; counts matched exactly (`organizations=2`, `users=2`,
  `leads=2`, `lead_notes=1`, `automation_runs=4`, `notifications=4`, Alembic head
  `0003_phase8_ai_kinds`). Neon restore drill itself **not performed** (no Neon account).

### Verification performed (2026-12-15)

| Check | Result |
|---|---|
| Backend `ruff check app tests` | Pass, no findings |
| Backend `pytest -q` | **287 passed**, 1 third-party Starlette/httpx deprecation warning (Phase 9 baseline 268 + 19 new) |
| Backend coverage (`app/` scope) | **94%** (4,570 statements, 257 missed), preserved from Phase 9 baseline (94%) |
| SQLite Alembic round trip + `alembic check` + models | Pass |
| PostgreSQL 17 Alembic on fresh throwaway DB (`upgrade head`, `current` → `0003_phase8_ai_kinds`, `check` no drift, 13 domain tables, `downgrade base`, re-upgrade head) | Pass |
| PostgreSQL production-mode live API smoke (`tests/phase10_postgresql.py`) | **42/42 checks passed** |
| `pg_dump` / `pg_restore` restore drill (local PostgreSQL 17) | Pass; all counts and Alembic head matched |
| Phase 9 live E2E (`tests/phase9_e2e.py`, temp SQLite) | **74/74 passed** (regression check after hardening) |
| Backend `pip-audit` | No known vulnerabilities |
| Frontend `npm run typecheck` | Pass |
| Frontend `npm test -- --run` | **63 passed / 12 files** (62 + 1 new cold-start error test) |
| Frontend `npm audit` (prod and full) | 0 vulnerabilities |
| Frontend `npm run build` with `VITE_API_BASE_URL=http://127.0.0.1:8034` | Pass; one ~1 MB chunk warning (unchanged); `dist/_redirects` and `dist/_headers` present |
| Frontend build without `VITE_API_BASE_URL` | Fails fast with clear error (verified) |
| Live hosted API/browser checks (Cloudflare/Render/Neon) | **Not performed / Not verified** |
| Git commit/push | **Not performed** |

### Environment variables (production)

Backend: `APP_ENV=production`, `DEBUG=false`, `LOG_LEVEL=INFO`, `PYTHON_VERSION=3.12.10`,
`DATABASE_URL` (Neon PostgreSQL), `JWT_SECRET_KEY` (random ≥32), `SCHEDULER_TRIGGER_TOKEN` (random
≥32, separate), `FRONTEND_ORIGIN` (exact HTTPS Pages origin, comma-separated allowed),
`EXPOSE_API_DOCS=false`, `SCHEDULER_ENABLED=true`, `SCHEDULER_POLL_SECONDS=60`,
`AI_ENABLED=false`, optional `GEMINI_API_KEY` (server-side only).
Frontend (Cloudflare build env): `VITE_API_BASE_URL=https://<service>.onrender.com`,
`VITE_API_PREFIX=/api/v1`.
GitHub repository secrets: `RENDER_BACKEND_URL`, `SCHEDULER_TRIGGER_TOKEN`.

### URLs

- Development: frontend `http://localhost:5173`, API `http://localhost:8000`, docs
  `http://localhost:8000/api/docs`.
- Production (placeholders; not provisioned): frontend `https://<project>.pages.dev`, API
  `https://<service>.onrender.com`, health `https://<service>.onrender.com/health`, scheduler trigger
  `https://<service>.onrender.com/api/v1/internal/scheduler/tick`.

### Limitations and remaining manual steps

1. Create Neon Free account/project/database (no payment details), confirm Free plan and TLS; copy
   pooled URL to Render and direct URL for migrations/dumps.
2. Push/prepare your own Git remote only with explicit authorization; create Render Free web
   service via Blueprint `render.yaml` or manually; set `DATABASE_URL` and `FRONTEND_ORIGIN`; keep
   generated `JWT_SECRET_KEY`/`SCHEDULER_TRIGGER_TOKEN` in Render only.
3. Create Cloudflare Pages Free project from `frontend` with build `npm ci && npm run build`, output
   `dist`, env `VITE_API_BASE_URL` (HTTPS) and `VITE_API_PREFIX`; note Pages origin and update
   Render `FRONTEND_ORIGIN`.
4. Add GitHub repository secrets `RENDER_BACKEND_URL` and `SCHEDULER_TRIGGER_TOKEN`; run workflow
   manually once.
5. Execute live checks in `docs/PRODUCTION_CHECKLIST.md` (HTTPS, CORS, headers, auth, lead flow,
   public enquiry, dashboard, scheduler trigger, no secrets in logs) and record results.
6. Take a Neon manual snapshot and run a `pg_dump`/restore drill against Neon before storing real
   data; schedule owner-run exports (no automated backups on Free).
7. Known product limitations remain: email/SMS log-only, password reset log-only (dev), AI off/no
   live Gemini verification, demo seeding not implemented, single JS chunk ~1 MB, no real-time
   push, single worker/scheduler, best-effort free-tier scheduling.

**Stop condition:** Phase 10 preparation/documentation complete. No Phase 11 work started, no
purchase/upgrade, no Git commit/push, no live deployment. Awaiting explicit approval.

---

## Post-Phase 10 follow-ups (uncommitted)

Two small owner-requested changes were made after the Phase 10 report. Nothing was committed,
pushed or deployed, and no provider was contacted.

### Automation email status

`GET /api/v1/automations/email-status` (auth required, declared above `/automations/{id}`) returns
`{ "enabled": <bool>, "provider": <name> }` so the Automation Page banner reflects live
configuration instead of a static assumption. The frontend contract, real adapter and mock adapter
were updated together. The API contract remains **52 paths / 63 operations**.

### AI generation rate limits

AI generation now enforces three additive, configurable sliding-window limits in the existing
database-backed limiter:

| Setting | Default | Window | Scope |
|---|---|---|---|
| `AI_RATE_LIMIT_PER_USER_PER_HOUR` | `10` | 1 hour | user |
| `AI_RATE_LIMIT_PER_WORKSPACE_PER_DAY` | `30` | 24 hours | workspace |
| `AI_RATE_LIMIT_GLOBAL_PER_DAY` | `100` | 24 hours | global |

- `RateLimiter.consume_many` counts and inserts all buckets in one locked transaction: whichever
  bucket is full denies the request and none of the buckets is charged.
- The previous count-then-insert race is closed. PostgreSQL takes transaction-scoped advisory
  locks keyed by bucket (acquired in sorted order); SQLite issues `BEGIN IMMEDIATE` before
  counting. `consume` is a single-rule wrapper, so existing auth/public-form limits behave as
  before.
- Denials keep the existing `429 rate_limited` envelope with `Retry-After` and
  `X-RateLimit-*` headers.
- `AI_ENABLED=false` remains the default; list/apply/dismiss and the documented disabled-state
  503 behaviour are unchanged.
- `.env.example`, `.env.production.example`, `docs/BACKEND.md`, `docs/API_SPECIFICATION.md`,
  `docs/ARCHITECTURE.md` and `docs/DEPLOYMENT.md` were updated.

### Verification performed (2026-12-16)

| Check | Result |
|---|---|
| Backend `ruff check app tests` | Pass, no findings |
| Backend `pytest -q` (entire suite) | **305 passed**, 1 third-party Starlette/httpx deprecation warning |
| Rate-limit tests | 10 passed: all-or-nothing batch, single-bucket race (20 threads), shared-global race (12 threads) |
| AI endpoint tests | Additive per-user limit, workspace isolation, global limit across workspaces |
| Config tests | Defaults (10/30/100), overrides and positive-value validation |
| PostgreSQL 17 concurrency check (throwaway local database) | Pass: 12 concurrent 3-bucket batches with a global limit of 4 admitted exactly 4; 4 global and 4 user events |
| Frontend typecheck/test/build | Not rerun for this backend-only change |

**Stop condition:** follow-ups complete locally and uncommitted. No Git commit/push, no deployment,
no live Gemini call; production remains `AI_ENABLED=false`.
