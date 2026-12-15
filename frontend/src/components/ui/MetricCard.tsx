import { ArrowDownRight, ArrowUpRight } from 'lucide-react';
import type { ReactNode } from 'react';
import { cn } from '@/utils/cn';

export type MetricDelta = {
  value: string;
  label: string;
  direction: 'up' | 'down' | 'flat';
};

export function MetricCard({
  label,
  value,
  hint,
  delta,
  emphasis = false,
  className,
}: {
  label: string;
  value: ReactNode;
  hint?: string;
  delta?: MetricDelta;
  /** Highlights the single most important metric on a screen. */
  emphasis?: boolean;
  className?: string;
}) {
  return (
    <div
      className={cn(
        'rounded-lg border border-border bg-surface px-5 py-4 shadow-xs',
        className,
      )}
    >
      <p className="text-small text-ink-tertiary">{label}</p>
      <p
        className={cn(
          'mt-2 text-metric font-semibold tabular',
          emphasis ? 'text-accent-600' : 'text-ink',
        )}
      >
        {value}
      </p>
      {delta || hint ? (
        <div className="mt-1.5 flex items-center gap-1.5">
          {delta ? (
            <span
              className={cn(
                'inline-flex items-center gap-0.5 text-caption font-medium',
                delta.direction === 'up'
                  ? 'text-success-600'
                  : delta.direction === 'down'
                    ? 'text-danger-600'
                    : 'text-ink-tertiary',
              )}
            >
              {delta.direction === 'up' ? (
                <ArrowUpRight className="size-3" strokeWidth={2} aria-hidden />
              ) : delta.direction === 'down' ? (
                <ArrowDownRight className="size-3" strokeWidth={2} aria-hidden />
              ) : null}
              {delta.value}
            </span>
          ) : null}
          <span className="text-caption text-ink-tertiary">
            {delta?.label ?? hint}
          </span>
        </div>
      ) : null}
    </div>
  );
}
