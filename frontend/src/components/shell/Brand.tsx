import { Waypoints } from 'lucide-react';
import { Link } from 'react-router-dom';
import { cn } from '@/utils/cn';

export function Brand({
  to = '/',
  tone = 'light',
  compact = false,
  className,
}: {
  to?: string;
  tone?: 'light' | 'dark';
  compact?: boolean;
  className?: string;
}) {
  return (
    <Link
      to={to}
      className={cn('inline-flex items-center gap-2.5 rounded-md', className)}
      aria-label={compact ? 'LeadFlow AI home' : undefined}
    >
      <span className="flex size-8 shrink-0 items-center justify-center rounded-md bg-accent-500 text-white">
        <Waypoints className="size-4.5" strokeWidth={2} aria-hidden />
      </span>
      {compact ? null : (
        <span className="flex items-baseline gap-1.5">
          <span
            className={cn(
              'text-[0.9375rem] font-semibold tracking-tight',
              tone === 'dark' ? 'text-white' : 'text-ink',
            )}
          >
            LeadFlow
          </span>
          <span
            className={cn(
              'rounded-[4px] border px-1 text-[10px] font-medium tracking-wide',
              tone === 'dark'
                ? 'border-sidebar-border text-sidebar-ink-muted'
                : 'border-border-strong text-ink-tertiary',
            )}
          >
            AI
          </span>
        </span>
      )}
    </Link>
  );
}
