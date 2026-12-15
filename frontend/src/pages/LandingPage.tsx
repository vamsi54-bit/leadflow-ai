import {
  ArrowRight,
  BarChart3,
  CalendarCheck2,
  Check,
  CircleDot,
  Inbox,
  MailCheck,
  ShieldCheck,
  Sparkles,
  Users,
  Workflow,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { Badge, PriorityBadge, StatusBadge } from '@/components/ui/Badge';
import { MarketingLayout, MarketingSection } from '@/layouts/MarketingLayout';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';

const features = [
  {
    icon: Inbox,
    title: 'One inbox for every enquiry',
    body: 'Website form, phone, walk-in, referral and WhatsApp enquiries land in the same list with source, owner and contact preference attached.',
  },
  {
    icon: CalendarCheck2,
    title: 'Follow-ups that do not slip',
    body: 'Today, overdue and upcoming are separate buckets. Completing a follow-up records the contact time and updates the lead.',
  },
  {
    icon: Workflow,
    title: 'Automation without mystery',
    body: 'Five focused workflows. Every run records whether it succeeded, failed or was skipped — and why.',
  },
  {
    icon: BarChart3,
    title: 'Numbers with definitions',
    body: 'Conversion, response time and follow-up completion are computed from the same lead records you work with, with the formula shown.',
  },
  {
    icon: Sparkles,
    title: 'Optional AI, never automatic',
    body: 'Suggestions are drafts for a counsellor to review. Nothing changes a lead until a person applies it, and AI is off until configured.',
  },
  {
    icon: ShieldCheck,
    title: 'Built for a small team',
    body: 'Owner assignment, notes and a full activity trail. No enterprise configuration before the first enquiry can be answered.',
  },
];

const workflows = [
  {
    name: 'Acknowledge new enquiries',
    trigger: 'Enquiry created',
    detail: 'Sends a confirmation so a parent is not left waiting silently.',
  },
  {
    name: 'Alert the owner',
    trigger: 'Enquiry created',
    detail: 'Summarises the course interest, source and contact details for the owner.',
  },
  {
    name: 'Remind about due follow-ups',
    trigger: 'Follow-up due',
    detail: 'One reminder when a scheduled call becomes due.',
  },
  {
    name: 'Revive inactive leads',
    trigger: 'No contact for N days',
    detail: 'Creates a re-engagement follow-up after a configurable gap.',
  },
  {
    name: 'Notify on a milestone',
    trigger: 'Status changed',
    detail: 'Tells the team when a lead becomes qualified or converted.',
  },
];

const definitions = [
  {
    label: 'Conversion rate',
    value: 'Converted ÷ active leads',
    note: 'Archived leads are excluded everywhere by default.',
  },
  {
    label: 'Cohort conversion',
    value: 'Converted ÷ enquiries created in range',
    note: 'Answers "of the people who enquired in this period, how many joined?"',
  },
  {
    label: 'Follow-up completion',
    value: 'Completed ÷ (completed + cancelled + open overdue)',
    note: 'Only follow-ups due inside the selected range are counted.',
  },
  {
    label: 'First response time',
    value: 'Hours from enquiry to first follow-up',
    note: 'Shown as an average, with an em dash when there is not enough data.',
  },
];

export function LandingPage() {
  useDocumentTitle('LeadFlow AI');

  return (
    <MarketingLayout>
      <section className="relative overflow-hidden px-4 pt-14 pb-12 sm:px-6 sm:pt-18 sm:pb-16 lg:px-8">
        <div
          className="pointer-events-none absolute inset-x-0 top-0 h-[420px] bg-[radial-gradient(70%_100%_at_50%_0%,var(--color-accent-50),transparent)]"
          aria-hidden
        />
        <div className="relative mx-auto grid w-full max-w-[1180px] items-center gap-12 lg:grid-cols-[1.02fr_0.98fr]">
          <div>
            <p className="inline-flex items-center gap-1.5 rounded-full border border-accent-100 bg-accent-50 px-2.5 py-1 text-caption font-medium text-accent-700">
              <CircleDot className="size-3" strokeWidth={2.25} aria-hidden />
              Lead management for coaching institutes
            </p>
            <h1 className="mt-4 max-w-xl text-hero text-ink">
              Every enquiry answered. Every follow-up remembered.
            </h1>
            <p className="mt-4 max-w-lg text-body text-ink-secondary sm:text-[1rem] sm:leading-7">
              LeadFlow AI keeps admissions enquiries, counsellor notes and follow-ups in one
              workspace — so a parent who asked about the next batch hears back before they call
              another institute.
            </p>
            <div className="mt-7 flex flex-wrap items-center gap-3">
              <Link
                to="/register"
                className="inline-flex h-10 items-center gap-1.5 rounded-md bg-accent-500 px-4 text-body font-medium text-white shadow-sm transition-colors hover:bg-accent-600"
              >
                Create a workspace
                <ArrowRight className="size-4" strokeWidth={2} aria-hidden />
              </Link>
              <Link
                to="/login"
                className="inline-flex h-10 items-center rounded-md border border-border-strong bg-surface px-4 text-body font-medium text-ink shadow-xs transition-colors hover:bg-surface-subtle"
              >
                Sign in
              </Link>
            </div>
            <p className="mt-3 text-caption text-ink-tertiary">
              No credit card. Create a workspace and start recording real enquiries.
            </p>

            <dl className="mt-9 grid max-w-lg grid-cols-3 gap-4 border-t border-border pt-5">
              {[
                ['One', 'place for every enquiry'],
                ['Zero', 'follow-ups lost in a notebook'],
                ['Always', 'a person reviews AI drafts'],
              ].map(([term, description]) => (
                <div key={term}>
                  <dt className="text-h3 text-ink">{term}</dt>
                  <dd className="mt-0.5 text-caption text-ink-tertiary">{description}</dd>
                </div>
              ))}
            </dl>
          </div>

          <div className="relative">
            <div
              className="absolute -inset-3 rounded-xl bg-accent-100/50 blur-2xl"
              aria-hidden
            />
            <div className="relative overflow-hidden rounded-xl border border-border bg-surface shadow-lg">
              <div className="flex items-center justify-between gap-3 border-b border-border bg-surface-subtle px-4 py-2.5">
                <div className="flex items-center gap-1.5" aria-hidden>
                  <span className="size-2 rounded-full bg-border-strong" />
                  <span className="size-2 rounded-full bg-border-strong" />
                  <span className="size-2 rounded-full bg-border-strong" />
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="text-caption text-ink-tertiary">Example workspace</span>
                  <Badge tone="neutral">Illustration</Badge>
                </div>
              </div>

              <div className="bg-canvas p-3 sm:p-4">
                <div className="rounded-lg border border-border bg-surface shadow-xs">
                  <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-3">
                    <div>
                      <p className="text-small font-medium text-ink">Today at Verma Academy</p>
                      <p className="text-caption text-ink-tertiary">
                        What needs attention before 6 pm
                      </p>
                    </div>
                    <span className="inline-flex size-7 items-center justify-center rounded-full bg-accent-50 text-caption font-semibold text-accent-700">
                      PM
                    </span>
                  </div>
                  <div className="grid grid-cols-3 divide-x divide-border border-b border-border">
                    {[
                      ['18', 'Follow-ups due'],
                      ['4', 'Overdue'],
                      ['42', 'New this week'],
                    ].map(([value, label]) => (
                      <div key={label} className="px-3 py-3">
                        <p className="text-[1.125rem] font-semibold text-ink tabular">{value}</p>
                        <p className="text-[11px] text-ink-tertiary">{label}</p>
                      </div>
                    ))}
                  </div>
                  <ul className="divide-y divide-border">
                    {[
                      {
                        name: 'Ananya Sharma',
                        course: 'JEE Advanced',
                        when: '9:15 am',
                        status: 'qualified' as const,
                        priority: 'urgent' as const,
                      },
                      {
                        name: 'Kabir Nair',
                        course: 'NEET UG',
                        when: '11:30 am',
                        status: 'contacted' as const,
                        priority: 'high' as const,
                      },
                      {
                        name: 'Meera Patel',
                        course: 'Foundation',
                        when: '4:30 pm',
                        status: 'new' as const,
                        priority: 'medium' as const,
                      },
                    ].map((row) => (
                      <li key={row.name} className="flex items-center gap-3 px-4 py-2.5">
                        <span className="flex size-7 shrink-0 items-center justify-center rounded-full bg-surface-sunken text-[10px] font-medium text-ink-secondary">
                          {row.name
                            .split(' ')
                            .map((part) => part[0])
                            .join('')}
                        </span>
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-small font-medium text-ink">{row.name}</p>
                          <p className="truncate text-caption text-ink-tertiary">
                            {row.course} · {row.when}
                          </p>
                        </div>
                        <div className="flex shrink-0 items-center gap-1.5">
                          <StatusBadge status={row.status} className="hidden sm:inline-flex" />
                          <PriorityBadge priority={row.priority} />
                        </div>
                      </li>
                    ))}
                  </ul>
                  <div className="flex items-center justify-between border-t border-border px-4 py-2.5">
                    <span className="text-caption text-ink-tertiary">3 of 18 follow-ups</span>
                    <span className="inline-flex items-center gap-1 text-caption font-medium text-accent-600">
                      Open follow-up centre
                      <ArrowRight className="size-3" strokeWidth={2} aria-hidden />
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="border-y border-border bg-surface px-4 py-6 sm:px-6 lg:px-8">
        <div className="mx-auto grid w-full max-w-[1180px] gap-4 text-small text-ink-secondary sm:grid-cols-3">
          {[
            'No fake customer logos or testimonials on this page',
            'Every number in the product comes from its own data',
            'AI stays off until a provider is configured',
          ].map((text) => (
            <p key={text} className="flex items-center gap-2">
              <Check className="size-4 shrink-0 text-success-600" strokeWidth={2} aria-hidden />
              {text}
            </p>
          ))}
        </div>
      </section>

      <MarketingSection
        id="product"
        eyebrow="The product"
        title="Built around the work, not a dashboard demo"
        description="A coaching institute runs on returning calls, batch timings and fee conversations. LeadFlow AI is shaped around those tasks."
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((feature) => {
            const Icon = feature.icon;
            return (
              <article
                key={feature.title}
                className="rounded-lg border border-border bg-surface p-5 shadow-xs"
              >
                <span className="flex size-8 items-center justify-center rounded-md border border-accent-100 bg-accent-50 text-accent-600">
                  <Icon className="size-4" strokeWidth={1.75} aria-hidden />
                </span>
                <h3 className="mt-3 text-h3 text-ink">{feature.title}</h3>
                <p className="mt-1.5 text-small text-ink-secondary">{feature.body}</p>
              </article>
            );
          })}
        </div>
      </MarketingSection>

      <MarketingSection
        id="workflows"
        eyebrow="How it works"
        title="From enquiry to admission, with a record at each step"
        className="border-y border-border bg-surface"
      >
        <div className="grid gap-6 lg:grid-cols-3">
          {[
            {
              step: '01',
              title: 'Enquiries arrive in one place',
              body: 'Share the public enquiry form or add a lead from a phone call or walk-in. Duplicate email and phone numbers are flagged instead of silently creating a second record.',
            },
            {
              step: '02',
              title: 'A counsellor owns the next step',
              body: 'Set priority and owner, write a note, and schedule the next call. The follow-up centre groups work by due date so the day has an order.',
            },
            {
              step: '03',
              title: 'The team sees what happened',
              body: 'Status changes, notes and completed follow-ups appear on the lead timeline. Analytics reads the same events — no separate spreadsheet to reconcile.',
            },
          ].map((item) => (
            <div key={item.step} className="relative rounded-lg border border-border bg-canvas p-5">
              <span className="text-caption font-semibold tracking-[0.1em] text-accent-600">
                {item.step}
              </span>
              <h3 className="mt-2 text-h2 text-ink">{item.title}</h3>
              <p className="mt-2 text-small text-ink-secondary">{item.body}</p>
            </div>
          ))}
        </div>
      </MarketingSection>

      <MarketingSection
        id="automation"
        eyebrow="Automation"
        title="Five workflows, and an honest log"
        description="Automation should reduce missed replies, not hide what happened. Every run is recorded with its outcome."
      >
        <div className="grid gap-8 lg:grid-cols-[1.15fr_0.85fr]">
          <div className="overflow-hidden rounded-lg border border-border bg-surface shadow-xs">
            <ul className="divide-y divide-border">
              {workflows.map((workflow) => (
                <li key={workflow.name} className="flex items-start gap-3 px-5 py-4">
                  <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-md bg-surface-sunken text-ink-secondary">
                    <Workflow className="size-3.5" strokeWidth={1.75} aria-hidden />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-small font-medium text-ink">{workflow.name}</p>
                    <p className="mt-0.5 text-caption text-ink-tertiary">{workflow.detail}</p>
                  </div>
                  <Badge tone="neutral" className="mt-0.5 shrink-0">
                    {workflow.trigger}
                  </Badge>
                </li>
              ))}
            </ul>
            <div className="border-t border-border bg-surface-subtle px-5 py-3">
              <p className="text-caption text-ink-tertiary">
                When email delivery is not configured, the run and its message are recorded as
                logged — never shown as sent.
              </p>
            </div>
          </div>

          <div className="rounded-lg border border-border bg-surface p-5 shadow-xs">
            <span className="flex size-8 items-center justify-center rounded-md border border-success-100 bg-success-50 text-success-600">
              <MailCheck className="size-4" strokeWidth={1.75} aria-hidden />
            </span>
            <h3 className="mt-3 text-h3 text-ink">What a run shows</h3>
            <ul className="mt-3 space-y-2.5 text-small text-ink-secondary">
              {[
                'Which workflow ran and for which lead',
                'Whether it succeeded, failed or was skipped',
                'The reason for a skip, such as a missing recipient',
                'The delivery record, with a clear status legend',
              ].map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <Check
                    className="mt-0.5 size-3.5 shrink-0 text-success-600"
                    strokeWidth={2.25}
                    aria-hidden
                  />
                  {item}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </MarketingSection>

      <MarketingSection
        id="analytics"
        eyebrow="Analytics"
        title="Definitions you can check"
        description="Each metric states how it is calculated. No blended score, no unsourced percentage."
        className="border-y border-border bg-surface"
      >
        <div className="grid gap-3 sm:grid-cols-2">
          {definitions.map((item) => (
            <div key={item.label} className="rounded-lg border border-border bg-canvas p-5">
              <p className="text-label font-medium text-ink">{item.label}</p>
              <p className="mt-1 font-mono text-small text-accent-700">{item.value}</p>
              <p className="mt-2 text-caption text-ink-tertiary">{item.note}</p>
            </div>
          ))}
        </div>
        <div className="mt-6 flex flex-col gap-3 rounded-lg border border-border bg-canvas p-5 sm:flex-row sm:items-center sm:justify-between">
          <p className="flex items-start gap-2 text-small text-ink-secondary">
            <Users className="mt-0.5 size-4 shrink-0 text-ink-tertiary" strokeWidth={1.75} aria-hidden />
            Filter by date range, status, source and course. Every chart has a readable summary
            underneath, not colour alone.
          </p>
          <Link
            to="/login"
            className="inline-flex shrink-0 items-center gap-1 text-small font-medium text-accent-600 hover:text-accent-700"
          >
            Sign in to explore
            <ArrowRight className="size-3.5" strokeWidth={2} aria-hidden />
          </Link>
        </div>
      </MarketingSection>

      <section className="px-4 py-14 sm:px-6 sm:py-16 lg:px-8">
        <div className="mx-auto w-full max-w-[1180px] overflow-hidden rounded-xl bg-sidebar px-6 py-10 sm:px-10 sm:py-12">
          <div className="flex flex-col gap-8 lg:flex-row lg:items-center lg:justify-between">
            <div className="max-w-xl">
              <p className="text-caption font-medium tracking-[0.12em] text-accent-300 uppercase">
                Start with your own workspace
              </p>
              <h2 className="mt-2 text-[1.75rem] font-semibold tracking-tight text-white sm:text-[2rem]">
                Open a workspace built for a day&apos;s admissions work.
              </h2>
              <p className="mt-2 text-small text-sidebar-ink">
                Create a workspace to triage enquiries, schedule follow-ups, review automation
                logs and read analytics computed from your own records.
              </p>
            </div>
            <div className="flex shrink-0 flex-wrap gap-2">
              <Link
                to="/login"
                className="inline-flex h-10 items-center gap-1.5 rounded-md bg-accent-500 px-4 text-body font-medium text-white transition-colors hover:bg-accent-400"
              >
                Create a workspace
                <ArrowRight className="size-4" strokeWidth={2} aria-hidden />
              </Link>
              <Link
                to="/login"
                className="inline-flex h-10 items-center rounded-md border border-sidebar-border px-4 text-body font-medium text-sidebar-ink transition-colors hover:bg-sidebar-raised hover:text-white"
              >
                Sign in
              </Link>
            </div>
          </div>
        </div>
      </section>
    </MarketingLayout>
  );
}
