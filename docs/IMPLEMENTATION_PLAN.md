# Implementation Plan — LeadFlow AI

**Status:** Draft for approval (Phase 1)
**Version:** 1.0
**Last updated:** 2026-12-07
**Governs:** Phases 2–10 of `MASTER_BUILD_PROMPT.md`

This plan turns the architecture into ordered, verifiable work. It is a **contract about
sequence and acceptance**, not a promise about dates. Each phase ships something demonstrable,
gets its own report, and stops for approval.

Companion documents, all normative: `ARCHITECTURE.md` (how the system is built),
`DATABASE_SCHEMA.md` (tables, constraints, enums), `API_SPECIFICATION.md` (the HTTP contract).

---

## 1. Rules of engagement

1. One phase at a time. No phase starts before the previous one is approved.
2. No phase is "done" until its acceptance criteria have been executed and their output recorded.
3. Documentation is updated in the same phase as the code it describes, not afterwards.
4. Any change to `DATABASE_SCHEMA.md` or `API_SPECIFICATION.md` during implementation is recorded
   in the change log at the bottom of this file, with the reason.
5. No dependency is added without stating what problem it solves and what it costs in maintenance.
6. Nothing is described as working until it has been observed working.

---

## 2. Critical path and dependency graph

```mermaid
flowchart LR
    P0[0 Environment] --> P1[1 Architecture]
    P1 --> P2[2 Design system]
    P1 --> P4[4 Backend foundation]
    P2 --> P3[3 Frontend pages]
    P4 --> P5[5 Auth + leads]
    P3 --> P7[7 Integration]
    P5 --> P6[6 Automation]
    P6 --> P7
    P7 --> P8[8 AI]
    P8 --> P9[9 QA]
    P9 --> P10[10 Deployment]
```

Phase 2 and Phase 4 are independent and could run in either order; the prompt's order is kept
because a working design system makes the integration phase faster and the backend has no
dependency on it.

---

## 3. Phase 2 — Design system and frontend foundation

**Goal:** a polished, responsive application shell and component library with no product pages yet.

### Work packages

| # | Package | Key files | Acceptance |
|---|---|---|---|
| 2.1 | Scaffold Vite + React + TypeScript + Tailwind | `frontend/package.json`, `vite.config.ts`, `tsconfig.json`, `postcss.config.js`, `src/main.tsx` | `npm run dev` serves a blank app; `npm run build` succeeds; no console errors |
| 2.2 | Design tokens | `src/styles/tokens.css`, `tailwind.config.ts` | Colour, type scale, spacing, radius, shadow and motion tokens exist as CSS variables and Tailwind theme values; documented in `docs/DESIGN_SYSTEM.md` |
| 2.3 | Typography + font loading | `index.html`, `tokens.css` | Inter self-hosted or system fallback; no layout shift on load |
| 2.4 | Primitives | `components/ui/Button.tsx`, `Input.tsx`, `Textarea.tsx`, `Select.tsx`, `Checkbox.tsx`, `Switch.tsx` | Every state (hover, focus-visible, disabled, invalid, loading) implemented with keyboard support |
| 2.5 | Overlays | `Dialog.tsx`, `DropdownMenu.tsx`, `Tooltip.tsx`, `Popover.tsx` | Focus trap, Escape to close, focus restored, scroll lock, ARIA roles |
| 2.6 | Data display | `Table.tsx`, `StatusBadge.tsx`, `PriorityBadge.tsx`, `MetricCard.tsx`, `Pagination.tsx` | Dense table at 1280px, stacked cards below 768px |
| 2.7 | Feedback | `Toast.tsx` + provider, `Skeleton.tsx`, `EmptyState.tsx`, `ErrorState.tsx`, `Spinner.tsx` | Toast queue with auto-dismiss, skeletons match real layouts |
| 2.8 | App shell | `layouts/AppShell.tsx`, `Sidebar.tsx`, `Topbar.tsx`, `MobileNav.tsx` | Sidebar collapses to a drawer under 1024px; active route indicated; workspace switcher placeholder disabled (no fake control) |
| 2.9 | Component gallery | `pages/dev/Components.tsx` (dev-only route) | Every component rendered in every state; route absent from production build |
| 2.10 | Foundation tests | `src/components/ui/*.test.tsx`, `vitest.config.ts` | Button, Dialog, Table, Toast covered; `npm run test` green |

### Decisions to make inside the phase

- Exact colour values for the warm off-white / charcoal / blue palette, checked for WCAG AA
  contrast (4.5:1 body text, 3:1 large text and UI borders).
- Sidebar treatment (fixed narrow rail vs 240 px panel) — decided by rendering both at 1280 px.
- Whether the shell uses a top command bar (search + shortcuts) now or in Phase 3.

### Explicitly out of scope

No data fetching, no routing beyond shell routes, no product pages, no backend calls.

### Acceptance gate

`npm run build` and `npm run test` pass; the shell renders at 360, 768, 1024, 1280 and 1536 px
without horizontal scroll; keyboard navigation reaches every control; Lighthouse accessibility on
the gallery route ≥ 95; design system documented in `docs/DESIGN_SYSTEM.md`.

---

## 4. Phase 3 — Frontend product pages

**Goal:** all ten page areas built on the design system, running on typed mock adapters.

### Work packages

| # | Package | Routes | Notes |
|---|---|---|---|
| 3.1 | Landing page | `/` | Hero, product preview (real component screenshots, not fake charts), features, how it works, automation overview, analytics preview, CTA, footer. No lorem ipsum, no invented customer logos or testimonials |
| 3.2 | Auth screens | `/login`, `/register`, `/forgot-password`, `/reset-password` | Validation mirrors §3.3 of the API spec; inline errors; loading and server-error states |
| 3.3 | Public enquiry form | `/enquiry/:formKey` | Standalone layout, mobile-first, success screen with reference code, duplicate and rate-limit messaging |
| 3.4 | Dashboard | `/app` | Five metrics, acquisition trend, source split, recent activity, upcoming follow-ups. Empty states when a series has no points |
| 3.5 | Lead list | `/app/leads` | Search (debounced 300 ms), filters, sort, pagination, row selection, bulk bar, create/edit dialog, delete confirm |
| 3.6 | Lead detail | `/app/leads/:id` | Contact card, enquiry card, timeline, notes composer, follow-up scheduler, status/priority controls, review-first AI panel |
| 3.7 | Follow-up center | `/app/follow-ups` | Scope tabs with counts, reschedule dialog, complete/cancel, overdue emphasis |
| 3.8 | Automation center | `/app/automation` | Five workflow cards with toggle, config dialog, run history table, delivery status legend explaining `logged` |
| 3.9 | Analytics | `/app/analytics` | Range picker, four charts, definition tooltips quoting §3.11 formulas |
| 3.10 | AI assistant | `/app/ai` | Status banner, per-lead actions, suggestion review with Apply/Dismiss, disclaimer, unavailable state |
| 3.11 | Settings | `/app/settings` | Profile, organization, public form link with copy button, demo reset (demo only) |
| 3.12 | Routing + guards | `src/router.tsx` | Protected/public-only guards, 404 page, error boundary |

### Mock layer

`src/services/mock/` implements the same typed interfaces as the real client, backed by
deterministic fixtures (248 leads, the same distribution as the demo seed). This section is the
original Phase 3 plan; Phase 7 kept the fixtures **only** for Vitest, resolved through the
`@api-adapter` build alias, so they are not imported by development or production bundles and no
runtime mock flag exists.

### Acceptance gate

Every page reachable and responsive at 360/768/1280/1536 px; every button performs its action
against the mock layer; forms validate; no dead links; no console errors; `npm run build` and
`npm run test` green; a manual click-through of all routes recorded in the phase report.

---

## 5. Phase 4 — Backend foundation

**Goal:** a running, tested backend with the full schema and no business endpoints yet.

### Work packages

| # | Package | Files | Acceptance |
|---|---|---|---|
| 4.1 | Settings | `app/core/config.py` | `pydantic-settings` reads `.env`; missing required value fails fast with a readable message; optional providers tolerated |
| 4.2 | Database engine | `app/database/session.py`, `app/database/base.py`, `types.py` | SQLite dev URL works; session dependency yields and closes; UTC handling verified |
| 4.3 | Models | `app/models/*.py` | All 13 tables from the schema doc, with checks, indexes and relationships |
| 4.4 | Alembic | `alembic.ini`, `alembic/env.py`, `versions/0001_initial.py` | `upgrade head` on an empty file produces the exact schema; no autogenerate diff afterwards |
| 4.5 | App factory + lifespan | `app/main.py` | App boots, `/health` and `/health/ready` respond, CORS restricted to `FRONTEND_ORIGIN` |
| 4.6 | Errors | `app/core/errors.py` | Domain exception → documented envelope; unhandled exception → `500 internal_error` with request id, no traceback in the body |
| 4.7 | Logging | `app/core/logging.py` | JSON-ish structured lines; request id present; no secrets in output |
| 4.8 | Rate limiter primitive | `app/core/rate_limit.py` | Sliding window over `rate_limit_events` with injectable clock |
| 4.9 | Tests | `tests/conftest.py`, `tests/test_health.py`, `tests/test_schema.py` | Fixtures create a migrated in-memory/temp DB; schema test asserts every CHECK rejects an invalid value |

### Acceptance gate

`pytest` green; `/health/ready` returns 200 with a real `SELECT 1`; killing the DB path makes it
return 503; `alembic upgrade head` then `alembic downgrade base` then `upgrade head` succeeds;
`ruff` (or flake8) clean.

---

## 6. Phase 5 — Authentication and lead management

### Work packages

| # | Package | Key behaviour | Tests |
|---|---|---|---|
| 5.1 | Password + tokens | argon2id hashing, JWT issue/verify, refresh rotation, reuse detection | hash roundtrip, tampered token, expired token, reuse revokes family |
| 5.2 | Registration | organization + owner + five automations provisioned in one transaction | duplicate email 409, weak password 422, default automations exist |
| 5.3 | Login / logout / me | generic 401, rate limit, session revoke | enumeration-safe, disabled account 403 |
| 5.4 | Password reset | hashed single-use token, 30 min, revokes sessions | used token rejected, expired rejected |
| 5.5 | Tenant scoping | dependency resolves `organization_id` from claims only | cross-org read/update/delete → 404 for every resource |
| 5.6 | Lead CRUD | create/list/get/patch/delete, filters, search, sort, pagination | validators, transitions, `converted_at`, activity rows |
| 5.7 | Status machine | transition table enforcement | each legal and illegal transition |
| 5.8 | Bulk actions | partial success reporting | archived ids skipped with reasons |
| 5.9 | Notes + activity | CRUD notes, activity feed | author permission, 404 on foreign note |
| 5.10 | Duplicate detection | email/phone match, `allow_duplicate` | 409 with existing id, override works |

### Acceptance gate

Full pytest suite green including the isolation matrix; every endpoint in §3.3–3.7 of the API
spec implemented and returning documented shapes; OpenAPI diff reviewed by hand against the spec.

---

## 7. Phase 6 — Follow-up and automation engine

### Work packages

| # | Package | Notes |
|---|---|---|
| 6.1 | Follow-up lifecycle | create/reschedule/complete/cancel/reopen, one-pending rule, bucket queries |
| 6.2 | Template renderer | allow-listed variables only, escaping, preview endpoint not required |
| 6.3 | Email abstraction | `EmailProvider` protocol; `NullProvider` (records `logged`), `SMTPProvider`; no fake success |
| 6.4 | Engine core | match → guard → idempotent insert → action → commit |
| 6.5 | API triggers | `lead_created`, `lead_status_changed` fired after commit |
| 6.6 | Scheduler | 60 s tick, `follow_up_due` and `lead_inactive`, bounded batch, retry backoff |
| 6.7 | Run history API | `/automation-runs`, `/notifications` with filters |
| 6.8 | Tests | double-fire produces one run; disabled automation skips; provider failure retries 3× then fails; no provider yields `logged`; time-travel tests for due and inactive |

### Acceptance gate

Seeded scenario proves each of the five workflows fires exactly once per event; run log matches
notification log; failure injection produces `failed` with `error_code` and no duplicate send;
scheduler can be run deterministically in tests with an injected clock.

**Honesty requirement:** the phase report states plainly whether email was actually transmitted
and to which provider, or that only `logged` notifications were produced.

---

## 8. Phase 7 — Frontend ↔ backend integration

### Work packages

| # | Package | Notes |
|---|---|---|
| 7.1 | API client | `fetch` wrapper, bearer injection, 401 → refresh → retry once, typed errors, request id surfaced |
| 7.2 | Auth state | `AuthProvider`, silent refresh on load, guards, redirect preservation |
| 7.3 | Service layer | one module per resource mirroring the API spec |
| 7.4 | Page wiring | dashboard, leads, detail, follow-ups, automation, analytics, AI, settings |
| 7.5 | Public form | no auth, form key from route, honeypot, reference screen |
| 7.6 | States | loading skeletons, error boundaries with retry, empty states with next action |
| 7.7 | Mock removal | delete `services/mock`, remove `VITE_USE_MOCKS`, verify no import remains |
| 7.8 | Seed demo | demo organization + fictional data via the documented seed command |

### Acceptance gate

Every page works against the real API on a cold database; no mock imports remain (`grep` proof);
demo and real accounts cannot see each other's data (manual + automated check); token expiry
mid-session recovers without a logout.

---

## 9. Phase 8 — AI integration

### Work packages

| # | Package | Notes |
|---|---|---|
| 8.1 | Provider protocol | `AIProvider.generate(...) -> ProviderOutput`; the service owns validation and persistence |
| 8.2 | Gemini adapter | REST call via stdlib `urllib`, bounded timeout, no automatic retry, quota/credential/5xx mapping, no SDK dependency |
| 8.3 | Prompt builders | four capabilities; stored lead fields only; escaped untrusted record; explicit "do not invent" instruction |
| 8.4 | Validation | strict Pydantic per kind; reject extra fields; reject contact details absent from input |
| 8.5 | Caching | `input_hash` reuse within 24 h |
| 8.6 | Apply flow | Phase 8 kinds reference-only; legacy categorisation/priority apply → activity; never automatic |
| 8.7 | UI | unavailable state, loading, error, disclaimer, review panel, tone selector, new insight/next-step cards |
| 8.8 | Tests | fake provider/transport: all four kinds, malformed JSON, schema mismatch, over-long, refusal, timeout, 429, invalid key, org isolation |

### Acceptance gate

Application fully usable with `GEMINI_API_KEY` unset (verified by running the suite twice);
invalid model output produces `502` and a `failed` row; generated content never mutates a lead or
sends a message; no key or prompt content appears in any response or frontend bundle (`grep` the
build output). A live Gemini call is only claimed if a real key was exercised.

---

## 10. Phase 9 — Testing and QA

### Work packages

| Area | Method |
|---|---|
| Backend regression | `pytest` full suite, coverage report, no skipped tests without a reason |
| Frontend unit | Vitest + React Testing Library on components, hooks, form validation |
| API contract | Generated OpenAPI vs this document; response shape snapshots |
| End-to-end flows | Manual scripted click-through (register → enquiry → follow-up → automation → analytics); Playwright only if the free dependency proves stable on Windows |
| Failure injection | DB down, provider down, AI 429, expired token, invalid id |
| Responsive | 360, 768, 1024, 1280, 1536 px on every route |
| Accessibility | keyboard-only pass, focus order, labels, contrast, Lighthouse a11y |
| Security | cross-tenant matrix, rate limits, secret scans, dependency audit |
| Analytics correctness | fixture with hand-computed expected numbers |

### Deliverables

`docs/QA_REPORT.md` with a table of every test, its result, and an explicit list of known
failures. Failing tests are reported, not hidden or deleted.

### Acceptance gate

Zero unhandled exceptions in logs during the full manual pass; zero browser console errors; all
P0/P1 defects fixed; remaining defects listed with severity and rationale.

---

## 11. Phase 10 — Deployment and documentation

| # | Package | Notes |
|---|---|---|
| 10.1 | Production build | `npm run build`, bundle analysis, no source maps with secrets |
| 10.2 | Backend packaging | `requirements.txt` (pinned), `Procfile`/start command, `gunicorn`/`uvicorn` guidance for Windows and Linux |
| 10.3 | PostgreSQL | `psycopg` driver, connection string, migration run, full suite against PG |
| 10.4 | Hosting plan | Free-tier options with real limits stated (spin-down, sleeping DB, row caps) |
| 10.5 | CORS + CSP | exact origin, strict CSP, no inline scripts |
| 10.6 | Docs | `README.md`, `docs/DEPLOYMENT.md`, `docs/TROUBLESHOOTING.md`, API docs, demo access |
| 10.7 | Checklist | pre-flight, post-deploy verification, rollback |

### Acceptance gate

Deployed URL serves the SPA and API; demo login works; `/health/ready` green; secrets absent from
the repo and from client bundles; deployment checklist executed step by step and recorded.

---

## 12. Risk register

| # | Risk | Likelihood | Impact | Mitigation | Phase |
|---|---|---|---|---|---|
| R1 | Design drifts into generic dashboard look | Medium | High | Reference-driven review against Linear/Stripe/Attio traits; component gallery review before pages | 2–3 |
| R2 | Schema churn during implementation | Medium | High | Docs-first, Alembic from day one, change log in this file | 4–9 |
| R3 | SQLite locks under scheduler + API writes | Medium | Medium | Short transactions, single worker, WAL mode, bounded batches | 6 |
| R4 | Email provider cannot be tested on free tier | High | Medium | `NullProvider` + explicit `logged` state; never claim delivery | 6 |
| R5 | Gemini free-tier limits change | Medium | Low | Optional feature, caching, graceful fallback | 8 |
| R6 | Node 26 incompatibility with a plugin | Low | Medium | Exact pins; fall back to Node 22 LTS if a blocker appears (ask first) | 2 |
| R7 | Windows path/permission issues in tooling | Medium | Low | All paths project-relative; no symlinks; documented PowerShell commands | 2–10 |
| R8 | Scope creep (multi-user, imports, SMS) | High | Medium | Non-goals list in the architecture doc; changes require explicit approval | all |
| R9 | Auth implementation error | Low | Critical | Small surface, dedicated test suite, review checklist, no custom crypto | 5 |
| R10 | Analytics numbers disagree between pages | Medium | High | One service module computes every metric; formulas documented; fixture test | 7–9 |

---

## 13. Testing strategy summary

| Layer | Tool | Scope | When |
|---|---|---|---|
| Backend unit | pytest | services, states, formulas, security primitives | 4–8, every change |
| Backend integration | pytest + httpx | routes against a migrated temp DB | 5–8 |
| Frontend unit | Vitest + RTL | components, hooks, schemas | 2–8 |
| Contract | pytest | OpenAPI vs spec | 9 |
| Manual E2E | Scripted checklist | full product flows | 3, 7, 9 |
| Performance | Lighthouse | landing, dashboard | 3, 9, 10 |
| Security | scripted + review | isolation, limits, secrets | 5, 9, 10 |

Test data: one deterministic fixture set with hand-computed expected analytics. No test depends on
the wall clock; a `Clock` dependency is injected everywhere time matters.

---

## 14. Effort estimate

Ranges are working sessions, not calendar promises, and assume one developer with AI assistance.

| Phase | Sessions | Largest unknown |
|---|---|---|
| 2 | 2–3 | Visual polish to a genuinely premium standard |
| 3 | 4–6 | Consistent quality across ten page areas |
| 4 | 2–3 | Migration correctness across engines |
| 5 | 3–4 | Auth edge cases and isolation tests |
| 6 | 3–4 | Scheduler determinism and retry semantics |
| 7 | 3–4 | State handling on every page |
| 8 | 1–2 | Provider output reliability |
| 9 | 2–3 | Defect volume |
| 10 | 1–2 | Free-tier constraints |

---

## 15. Definition of done (project level)

- All ten page areas work against the real backend with no mock code in production paths.
- A new visitor can register, capture an enquiry, see it on the dashboard, schedule a follow-up,
  receive an automation run in the log, and read analytics that match a hand calculation.
- Demo workspace is isolated, clearly labelled, and resettable.
- AI works when configured and degrades honestly when not.
- No secrets in the repository or the browser bundle.
- Tests pass, and the report says which ones do not.
- A reader can install, run and deploy the project from the documentation alone.

---

## 16. Change log

| Date | Phase | Change | Reason |
|---|---|---|---|
| 2026-12-07 | 1 | Initial plan created | Phase 1 deliverable |
| 2026-12-07 | 2 | Tailwind v4 CSS-first tokens in `src/styles/tokens.css` via `@theme`; no `tailwind.config.ts` or `postcss.config.js` | Tailwind v4's supported setup; one source of truth instead of a duplicated theme file |
| 2026-12-07 | 2 | Product routes mounted under `/app`; `/` redirects to `/app` until the Phase 3 landing page | Matches `ARCHITECTURE.md` and avoids a route migration once public pages exist |
| 2026-12-07 | 2 | Mobile drawer lives in `Sidebar.tsx`; no separate `MobileNav.tsx` | One navigation source and one breakpoint, rather than duplicated markup |
| 2026-12-07 | 2 | Table keeps its columns and scrolls horizontally below 768 px; list pages will render card rows | A generic table cannot infer a sensible stacked mapping from column names |
| 2026-12-07 | 2 | `cn()` extended with the semantic type scale | `tailwind-merge` classified `text-body` as a colour and silently dropped `text-white` |
