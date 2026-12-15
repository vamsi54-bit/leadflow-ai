import type { ReactNode } from 'react';
import { cn } from '@/utils/cn';

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: {
  icon: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn('flex flex-col items-center px-6 py-12 text-center', className)}>
      <span className="flex size-10 items-center justify-center rounded-full border border-border bg-surface-subtle text-ink-tertiary [&_svg]:size-5">
        {icon}
      </span>
      <p className="mt-3 text-h3 text-ink">{title}</p>
      {description ? (
        <p className="mt-1 max-w-xs text-small text-ink-tertiary">{description}</p>
      ) : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}
