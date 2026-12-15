import { ArrowLeft, Check } from 'lucide-react';
import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { Brand } from '@/components/shell/Brand';

const proofPoints = [
  'A single list for website, phone, walk-in and referral enquiries',
  'Today, overdue and upcoming follow-ups kept apart',
  'Every automation run logged with its outcome',
  'AI drafts that a counsellor reviews before anything changes',
];

export function AuthLayout({
  title,
  description,
  children,
  footer,
}: {
  title: string;
  description?: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <div className="grid min-h-full bg-canvas lg:grid-cols-[1.05fr_0.95fr]">
      <div className="flex min-h-full flex-col px-4 py-6 sm:px-8">
        <div className="flex items-center justify-between">
          <Brand />
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-small text-ink-tertiary transition-colors hover:text-ink"
          >
            <ArrowLeft className="size-3.5" strokeWidth={1.75} aria-hidden />
            Back to home
          </Link>
        </div>

        <main className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-[400px]">
            <h1 className="text-display text-ink">{title}</h1>
            {description ? (
              <p className="mt-2 text-body text-ink-secondary">{description}</p>
            ) : null}
            <div className="mt-7">{children}</div>
            {footer ? <div className="mt-6 text-small text-ink-secondary">{footer}</div> : null}
          </div>
        </main>

        <p className="text-center text-caption text-ink-tertiary">
          LeadFlow AI · Admissions follow-up for small institutes.
        </p>
      </div>

      <aside className="hidden border-l border-border bg-sidebar p-10 lg:flex lg:flex-col lg:justify-between xl:p-14">
        <div>
          <p className="text-caption font-medium tracking-[0.12em] text-accent-300 uppercase">
            Admissions, in order
          </p>
          <p className="mt-3 max-w-md text-[1.75rem] leading-9 font-semibold tracking-tight text-white">
            The desk a small coaching institute actually needs.
          </p>
          <ul className="mt-8 space-y-3">
            {proofPoints.map((point) => (
              <li key={point} className="flex items-start gap-2.5 text-small text-sidebar-ink">
                <span className="mt-0.5 flex size-4 shrink-0 items-center justify-center rounded-full bg-sidebar-raised">
                  <Check className="size-2.5 text-accent-300" strokeWidth={3} aria-hidden />
                </span>
                {point}
              </li>
            ))}
          </ul>
        </div>

        <div className="rounded-lg border border-sidebar-border bg-sidebar-raised p-4">
          <p className="text-caption font-medium tracking-[0.1em] text-sidebar-ink-muted uppercase">
            One workspace
          </p>
          <p className="mt-2 text-small text-sidebar-ink">
            Enquiries, notes, follow-ups and analytics stay with the institute that owns them.
          </p>
          <p className="mt-3 text-caption text-sidebar-ink-muted">
            Every number is computed from records saved on your server — never from sample data.
          </p>
        </div>
      </aside>
    </div>
  );
}

export function FormAlert({ children }: { children: ReactNode }) {
  return (
    <div
      className="rounded-md border border-danger-100 bg-danger-50 px-3 py-2 text-small text-danger-700"
      role="alert"
    >
      {children}
    </div>
  );
}

export function FormSuccess({ children }: { children: ReactNode }) {
  return (
    <div
      className="rounded-md border border-success-100 bg-success-50 px-3 py-2 text-small text-success-700"
      role="status"
    >
      {children}
    </div>
  );
}
