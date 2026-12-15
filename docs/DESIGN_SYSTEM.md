# Design System — LeadFlow AI

**Status:** Implemented and verified. Phase 2 complete.
**Version:** 1.0
**Last updated:** 2026-12-07
**Applies to:** every screen in `frontend/`, public and authenticated.

This document is the visual contract. Components are built to it, reviewed against it, and any
deviation is recorded here rather than decided ad hoc in a component file.

---

## 1. Design intent

LeadFlow AI should read as an operations tool that a real institute uses daily, not a marketing
demo. The reference points are Linear (density and discipline), Stripe Dashboard (clarity of
numbers), Attio (calm data surfaces) and Vercel (typographic confidence).

Three adjectives drive every decision: **calm, precise, dense**.

- **Calm** — warm neutral surfaces, one accent colour, no decoration that does not carry meaning.
- **Precise** — aligned baselines, consistent 4 px rhythm, numbers that line up in columns.
- **Dense** — a working screen shows a lot without feeling crowded: 13–14 px body text, 44 px
  table rows, restrained whitespace.

### What this is not

No glassmorphism. No gradients except a single subtle one on the landing hero. No neon. No
emoji icons. No oversized rounded cards. No decorative illustrations. No drop-shadow stacks. No
"AI magic" sparkle motifs, because AI is a supporting tool, not the product.

---

## 2. Colour

### 2.1 Warm neutrals (the workspace)

| Token | Hex | Use | Contrast |
|---|---|---|---|
| `canvas` | `#F7F5F1` | App background behind all content | — |
| `surface` | `#FFFFFF` | Cards, tables, panels, inputs | — |
| `surface-subtle` | `#FBFAF7` | Table header, hovered rows, inset areas | — |
| `surface-sunken` | `#F1EEE8` | Segmented controls, code, wells | — |
| `border` | `#E5E1D8` | Default 1 px borders and dividers | — |
| `border-strong` | `#D6D1C6` | Input borders on focus-adjacent surfaces, table rules | — |
| `ink` | `#1A1C21` | Primary text, headings, values | 15.65:1 on canvas |
| `ink-secondary` | `#4A4F58` | Labels, secondary text | 7.56:1 on canvas |
| `ink-tertiary` | `#646A74` | Captions, helper text, metadata | 5.00:1 on canvas |
| `ink-disabled` | `#9499A2` | Disabled labels only — never body copy | 2.63:1 (decorative) |

The background is deliberately warm (`#F7F5F1`, not `#FAFAFA`). That warmth is what separates
this from a default dashboard template, and it makes pure white cards read as raised surfaces
without heavy shadows.

### 2.2 Sidebar (deep charcoal-navy)

| Token | Hex | Use | Contrast |
|---|---|---|---|
| `sidebar` | `#171A20` | Sidebar background | — |
| `sidebar-raised` | `#1F232B` | Workspace switcher, hovered nav item | — |
| `sidebar-border` | `#2A2F38` | Divider inside the sidebar | — |
| `sidebar-ink` | `#C6CBD4` | Nav labels | 10.70:1 on sidebar |
| `sidebar-ink-muted` | `#8B919D` | Section labels, inactive icons | 5.51:1 on sidebar |
| `sidebar-active` | `#232833` | Active nav item background | — |

### 2.3 Accent (restrained blue)

| Token | Hex | Use | Contrast |
|---|---|---|---|
| `accent-50` | `#EFF4FE` | Selected rows, subtle fills | — |
| `accent-100` | `#DCE7FD` | Badge background, focus halo | — |
| `accent-300` | `#8FB0F7` | Active nav icon on dark | 5.9:1 on sidebar |
| `accent-500` | `#3465E0` | Primary buttons, links, active states | 5.14:1 with white text |
| `accent-600` | `#2450C6` | Primary hover, pressed | 6.91:1 with white text |
| `accent-700` | `#1B3E9E` | Link hover on light surfaces | 8.54:1 on accent-50 |

One blue. It is never used decoratively — only for interactive affordance, selection and the
single most important number on a screen.

### 2.4 Semantic states

| Token | Text | Background | Use |
|---|---|---|---|
| Success | `#2C7A57` | `#EDF5F0` | Converted, completed, healthy |
| Warning | `#8A5A16` | `#FBF3E6` | Due soon, needs attention |
| Danger | `#B3423A` | `#FBEDEB` | Overdue, lost, destructive actions |
| Neutral | `#4A4F58` | `#F1EEE8` | Contacted, archived, inactive |

Measured contrast: success 4.70:1, warning 5.36:1, danger 4.90:1 on their own backgrounds — all
above the 4.5:1 AA threshold for normal text.

### 2.5 Semantic mapping

**Lead status** (colour + label, never colour alone):

| Status | Tone | Notes |
|---|---|---|
| `new` | accent (blue) | Fresh enquiries — the ones that need action |
| `contacted` | neutral | In progress, no special emphasis |
| `qualified` | warning (amber) | Worth attention, conversion pending |
| `converted` | success (green) | Won |
| `lost` | danger (red) | Closed unsuccessfully |
| `archived` | neutral | Out of the active pipeline |

**Lead priority:** `low` neutral · `medium` neutral with a filled dot · `high` warning · `urgent`
danger. Urgent must remain visually distinct from `lost`, so urgent badges use a solid dot and
`lost` uses none.

---

## 3. Typography

**Family:** Inter Variable, self-hosted via `@fontsource-variable/inter` (no Google Fonts request,
no runtime dependency, works offline). Fallback: `ui-sans-serif, system-ui, -apple-system,
"Segoe UI", sans-serif`.

**Numerals:** `font-variant-numeric: tabular-nums` on every metric, table number, and timestamp
column. Misaligned digits are the fastest way to look unfinished.

| Role | Size / line | Weight | Tracking | Use |
|---|---|---|---|---|
| Display | 30 / 36 | 600 | −0.022em | Landing hero, empty-page headline |
| H1 | 24 / 32 | 600 | −0.018em | Page title |
| H2 | 18 / 26 | 600 | −0.012em | Section title, dialog title |
| H3 | 15 / 22 | 600 | −0.006em | Card title, panel heading |
| Body | 14 / 22 | 400 | 0 | Default text, forms, descriptions |
| Body strong | 14 / 22 | 500 | 0 | Emphasis, table primary cell |
| Small | 13 / 20 | 400 | 0 | Table cells, secondary metadata |
| Label | 13 / 18 | 500 | 0.004em | Field labels, nav items |
| Caption | 12 / 16 | 500 | 0.006em | Helper text, axis labels, badge text |
| Metric | 28 / 32 | 600 | −0.02em | Dashboard stat values |

Rules:

- Never use font weights below 400 or above 600. Inter 700 is too heavy at these sizes.
- Headings use sentence case. No all-caps headings; the only uppercase permitted is a 11 px
  `text-transform: uppercase` eyebrow on the landing page, with 0.08em tracking.
- Maximum body line length 72 characters in prose, full width in tables.
- Truncate with an ellipsis and a `title` attribute; never wrap a table cell to three lines.

---

## 4. Spacing, radii, elevation

**Spacing scale (px):** 2, 4, 6, 8, 12, 16, 20, 24, 32, 40, 48, 64.
Everything is a multiple of 4 except 2 and 6 (icon optical alignment, badge padding).

Applied consistently:

| Context | Value |
|---|---|
| Page padding | 24 px (32 px ≥ 1440 px) |
| Card padding | 20 px (24 px for metric cards) |
| Gap between cards | 16 px |
| Gap between page sections | 32 px |
| Form field vertical rhythm | 16 px, label to input 6 px |
| Table cell padding | 12 px vertical, 16 px horizontal |
| Sidebar item padding | 8 px vertical, 10 px horizontal |
| Button padding | 0 12 px (sm), 0 14 px (md), 0 18 px (lg) |

**Radii:** `sm 6` (badges, small controls) · `md 8` (inputs, buttons) · `lg 10` (cards, panels) ·
`xl 12` (dialogs, drawers) · `full 999` (status pills, avatars).

Cards are 10 px, not 24 px. Excessive rounding is the single strongest "template" signal.

**Elevation** — shadows are almost invisible by design; borders do the work.

| Token | Value | Use |
|---|---|---|
| `shadow-xs` | `0 1px 2px rgba(26,28,33,0.04)` | Inputs, badges raised on sunken bg |
| `shadow-sm` | `0 1px 3px rgba(26,28,33,0.06), 0 1px 2px rgba(26,28,33,0.04)` | Cards, dropdowns |
| `shadow-md` | `0 4px 12px -2px rgba(26,28,33,0.08), 0 2px 4px -2px rgba(26,28,33,0.05)` | Popovers, sticky headers |
| `shadow-lg` | `0 12px 32px -8px rgba(26,28,33,0.16), 0 4px 8px -4px rgba(26,28,33,0.08)` | Dialogs, command palette |
| `focus-ring` | `0 0 0 2px #FFFFFF, 0 0 0 4px rgba(52,101,224,0.45)` | All focus-visible states |

---

## 5. Motion

| Interaction | Duration | Easing |
|---|---|---|
| Hover / colour change | 120 ms | `cubic-bezier(0.2, 0.8, 0.2, 1)` |
| Popover, dropdown, tooltip | 160 ms | same |
| Dialog / drawer | 200 ms | same |
| Sidebar expand / collapse | 180 ms | same |
| Skeleton pulse | 1.6 s loop | `ease-in-out` |

Rules: animate `opacity` and `transform` only. No layout-thrashing properties. Everything is
disabled under `prefers-reduced-motion: reduce`. No entrance animations on page load — content
appears immediately, because a dashboard that fades in on every navigation feels slower than it is.

---

## 6. Iconography

Lucide React, **stroke width 1.75**, sizes: 16 (default in buttons, nav, table actions), 18
(section headers, metric cards), 20 (page header, empty states). Icons never appear without a
label except in an icon-only button, which requires `aria-label` and a tooltip.

Icon colour follows text colour. The only place an icon takes the accent colour is the active
sidebar item and inline links.

---

## 7. Layout and responsive shell

```
┌──────────────┬─────────────────────────────────────────────┐
│              │  Topbar 56px                                │
│  Sidebar     ├─────────────────────────────────────────────┤
│  240px       │                                             │
│  (68px       │  Content, max-width 1320px, padding 24/32   │
│  collapsed)  │                                             │
│              │                                             │
└──────────────┴─────────────────────────────────────────────┘
```

| Breakpoint | Behaviour |
|---|---|
| < 768 | Sidebar off-canvas drawer (280 px) + overlay; topbar shows menu button; content padding 16 px; tables scroll horizontally, and list pages render card rows instead of a table |
| 768–1023 | Sidebar drawer; content padding 20 px; tables keep horizontal scroll |
| 1024–1439 | Sidebar expanded 240 px; content padding 24 px |
| ≥ 1440 | Sidebar 240 px; content padding 32 px; max content width 1320 px |

**Sidebar behaviour (decided):** fixed 240 px on desktop with a user-controlled collapse to a
68 px icon rail (persisted in `localStorage`); the rail shows tooltips on hover and focus. Below
1024 px it becomes a drawer opened from the topbar. The collapse control is a real button in the
sidebar footer, never a hover-only affordance.

Sidebar structure: brand → workspace switcher → primary nav (Dashboard, Leads, Follow-ups,
Automation, Analytics, AI Assistant) → footer (Settings, help, user menu). Counts appear as
right-aligned numerals, not badges, except for overdue follow-ups which may use a danger pill.

**Topbar:** page title and breadcrumb on the left, search field (centre, 320–480 px), then
notifications and user menu. Search is a real input in Phase 3; until then it is not rendered
rather than rendered disabled.

---

## 8. Components

Every component below is built with full state coverage and keyboard support before any page uses
it. The component gallery route renders every state side by side for review.

### Button

| Variant | Background | Text | Border | Use |
|---|---|---|---|---|
| Primary | `accent-500` → hover `accent-600` | white | none | One per view, the main action |
| Secondary | `surface` | `ink` | `border` | Supporting actions |
| Ghost | transparent → hover `surface-sunken` | `ink-secondary` | none | Toolbar and table actions |
| Danger | `danger` | white | none | Destructive confirmation only |
| Link | none | `accent-600` | none | Inline navigation |

Sizes: `sm` 32 px / 13 px text · `md` 36 px / 14 px · `lg` 40 px / 14 px.
States: default, hover, active (deeper background), focus-visible, disabled (50% opacity,
`cursor: not-allowed`), loading (spinner replaces the leading icon, label stays, `aria-busy`).
Icon-only buttons are 32×32 or 36×36 and require `aria-label`.

### Form controls

Input, Textarea, Select, Checkbox, Switch. The topbar search is composed from `Input` in Phase 3.
Height 36 px (textarea auto-grow, min 88 px). Border `border-strong`, radius 8 px, 14 px text,
placeholder `ink-tertiary`. Focus uses the focus ring, never a colour-only border change.
Invalid state: danger border, 12 px message with an alert icon, `aria-invalid`, `aria-describedby`.
Labels sit above the control, 13 px medium, with an optional `Required` marker as text — not a red
asterisk. Helper text sits below and is replaced by the error message rather than stacked under it.
Checkbox is a real `input` element; Switch is a real `button` with `role="switch"`. Both are
fully keyboard operable and programmatically labelled.

### Badge / StatusBadge

Height 20 px, radius full, 12 px medium text, 6 px dot. Four tones (accent, neutral, success,
warning, danger). Always includes the text label; colour is redundant information.

### Table

Header 40 px, `surface-subtle`, 12 px caption text in `ink-tertiary`, sortable columns show a
chevron only on hover or when active. Rows 44 px, 1 px `border` divider, hover `surface-subtle`.
Selection adds a 40 px leading column with a checkbox; selected rows use `accent-50`.
Numeric columns right-aligned with tabular figures. Row actions appear in a trailing `…` menu on
hover and on keyboard focus within the row — never permanently visible clutter.
Empty and loading states render inside the table body, preserving column widths. Below 768 px the
table scrolls horizontally; list pages are expected to render card rows rather than force a
five-column table onto a phone. The primitive does not guess a mobile layout from column names.

### Metric card

Label (13 px, `ink-tertiary`) → value (28 px, tabular) → optional delta with an arrow and period
label. No sparkline unless real series data is passed; a decorative line would be a lie. One
accent value per row when the metric is the primary KPI; the rest stay `ink`.

### Dialog

Max width 480 px (confirm) or 560 px (form), radius 12, `shadow-lg`, overlay
`rgba(26,28,33,0.45)` with no blur. Header (title + optional description), body, footer with
actions right-aligned and the primary action last. Focus trap, Escape closes, focus returns to the
trigger, background scroll locked, `role="dialog"` + `aria-modal` + labelled by title.

### Dropdown menu

Radius 8, `shadow-md`, 4 px padding, items 32 px with 16 px icons, destructive items in danger
tone separated by a divider. Arrow-key navigation, typeahead, Escape, click-outside, focus
restored on close.

### Popover

Anchored panel for filters and compact settings. `role="dialog"` with an accessible label, focus
moves to the panel on open, Escape and click-outside close it, and Escape restores focus to the
trigger. It does not lock scroll or trap focus — use Dialog for anything modal or destructive.

### Toast

Bottom-right on desktop, top-centre on mobile. Max 3 stacked, 5 s auto-dismiss (errors persist
until dismissed), 1 px border + `shadow-md`, 20 px icon, title 13 px medium + optional description
12 px. `aria-live="polite"`; errors use `role="alert"`. Never used for validation errors that
belong inline in a form.

### Skeleton and loading

Skeletons mirror the real layout (same row heights and column widths) on `surface-sunken` with a
gentle opacity pulse. A spinner is used only inside buttons and for route-level transitions longer
than 300 ms. Never a full-page spinner over known layout.

### Empty state

Centred, max 360 px: 20 px icon in a 40 px neutral circle, one 15 px sentence stating the fact,
one 13 px line stating the next action, one primary or secondary button. No illustrations.

### Error state

Distinct from empty: danger-toned icon, plain message ("Could not load leads"), a `Retry` button,
and the request id in 12 px `ink-tertiary` for support.

---

## 9. Data display conventions

| Concern | Rule |
|---|---|
| Dates | `7 Dec 2026` in tables; `7 Dec 2026, 2:30 pm` in detail views; relative (`2h ago`) only for activity, with the absolute value in `title` |
| Numbers | Thousands separators; percentages to one decimal (`27.0%`); never `27.04%` |
| Empty value | `—` (em dash), never `null`, `N/A` or `0` when the value is unknown |
| Currency | Not used in v1; if added, `₹1,20,000` with Indian grouping |
| Truncation | Names truncate at one line; emails truncate at the `@` boundary |
| Sort indicator | Visible on the active column only |
| Counts in nav | Plain numerals, `ink-tertiary`; danger pill only for overdue |

---

## 10. Content and microcopy

- Sentence case everywhere, including buttons. "Add lead", not "Add Lead".
- Verbs for actions: "Save changes", "Schedule follow-up", "Send reminder".
- No exclamation marks. No "Oops!", no emoji, no "magic".
- Errors state what happened and what to do: "Phone number is already on another lead. Open that
  lead or add a note instead."
- Empty states describe the situation, not the absence of data: "No follow-ups due today."
- AI surfaces always say what they are: "Suggested by AI · Review before sending", and the
  suggestion is visually distinct from user-entered content.
- Demo data is labelled in the UI: a "Demo workspace" chip in the sidebar, not a footnote.

---

## 11. Accessibility

Targets: WCAG 2.1 AA, keyboard-complete.

- Contrast: all text pairs measured (§2); the lowest text ratio shipped is 4.70:1.
- Every interactive element is reachable by Tab, with a visible `focus-ring` that is never
  `outline: none` without replacement.
- Touch targets ≥ 32 px (36 px for primary actions on mobile).
- Form controls always have a programmatic label; errors are announced via `aria-describedby`.
- Dialogs and drawers trap focus and restore it; the closed mobile drawer is `aria-hidden` and
  `inert`, so its links never enter the tab order.
- Status is never conveyed by colour alone — every badge has text.
- A skip-to-content link is the first focusable element in the app shell.
- `prefers-reduced-motion` disables all transitions.
- Page titles update per route; the document `lang` is `en`.

---

## 12. Anti-patterns (explicitly rejected)

| Rejected | Why |
|---|---|
| Purple/blue gradient hero text | The default AI-product cliché |
| Glassmorphic cards | Reduces legibility and reads as decoration |
| 24 px card radii | Loses the dense, tool-like feel |
| Emoji as icons | Inconsistent rendering, unprofessional |
| Coloured left border on every card | Visual noise with no information |
| Fake charts, fake avatars, invented testimonials | Dishonest; violates the product standard |
| Hover-only controls | Inaccessible on touch and keyboard |
| Six KPI cards in a row | Indistinguishable, unreadable at 1280 px |
| Dark mode | Out of scope for v1; tokens are structured to allow it later |

---

## 13. Implementation map

| Concern | File (Phase 2) |
|---|---|
| Tokens (CSS variables, `@theme`) | `src/styles/tokens.css` |
| Global base + resets | `src/styles/globals.css` |
| Font loading | `src/main.tsx` (`@fontsource-variable/inter`) |
| Class merge helper | `src/utils/cn.ts` |
| Focus trap helper | `src/utils/focus.ts` |
| Primitives | `src/components/ui/*.tsx` |
| Feedback primitives | `src/components/ui/Toast.tsx` (+ `toast-context.ts` for the hook), `Skeleton.tsx`, `EmptyState.tsx`, `ErrorState.tsx` |
| App shell | `src/layouts/AppShell.tsx`, `components/shell/Sidebar.tsx`, `Topbar.tsx` |
| Route tree | `src/App.tsx` — product routes under `/app`; `/` redirects until the Phase 3 landing page |
| Gallery route | `src/pages/dev/Components.tsx` (development builds only) |
| Component tests | `src/components/ui/*.test.tsx`, `src/layouts/AppShell.test.tsx` |

### Phase 2 status

| Area | Status |
|---|---|
| Specification (this document) | COMPLETE |
| Dependencies | INSTALLED (exact pins, 0 vulnerabilities) |
| Tokens and primitives | COMPLETE |
| App shell | COMPLETE |
| Component gallery | COMPLETE |
| Tests | COMPLETE — 26 passing |

Anything built that deviates from this document is either corrected or this document is amended
with the reason, in the same phase.
