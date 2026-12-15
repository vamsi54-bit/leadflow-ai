import type { ReactNode } from 'react';
import { cn } from '@/utils/cn';

/**
 * The single page heading. The topbar carries context; this carries the page
 * title, one sentence of purpose, and the primary action.
 */
export function PageHeader({
  title,
  description,
  actions,
  eyebrow,
  className,
}: {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
  eyebrow?: string;
  className?: string;
}) {
  return (
    <header className={cn('flex flex-wrap items-start justify-between gap-x-6 gap-y-3', className)}>
      <div className="min-w-0">
        {eyebrow ? (
          <p className="mb-1 text-caption font-medium tracking-[0.08em] text-ink-tertiary uppercase">
            {eyebrow}
          </p>
        ) : null}
        <h1 className="text-h1 text-ink">{title}</h1>
        {description ? (
          <p className="mt-1 max-w-2xl text-small text-ink-tertiary">{description}</p>
        ) : null}
      </div>
      {actions ? <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div> : null}
    </header>
  );
}
