import { ArrowDown, ArrowUp, ChevronsUpDown } from 'lucide-react';
import type { ComponentProps, ReactNode } from 'react';
import { cn } from '@/utils/cn';

export function Table({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <div className="w-full overflow-x-auto">
      <table className={cn('w-full border-collapse text-body', className)}>{children}</table>
    </div>
  );
}

export function THead({ className, ...props }: ComponentProps<'thead'>) {
  return <thead className={cn('bg-surface-subtle', className)} {...props} />;
}

export function TBody({ className, ...props }: ComponentProps<'tbody'>) {
  return <tbody className={cn('divide-y divide-border', className)} {...props} />;
}

export function TR({
  selected,
  interactive,
  className,
  ...props
}: ComponentProps<'tr'> & { selected?: boolean; interactive?: boolean }) {
  return (
    <tr
      className={cn(
        'transition-colors duration-[120ms]',
        interactive && 'hover:bg-surface-subtle',
        selected && 'bg-accent-50 hover:bg-accent-50',
        className,
      )}
      aria-selected={selected || undefined}
      {...props}
    />
  );
}

export function TH({
  sortable,
  sortDirection,
  onSort,
  align = 'left',
  className,
  children,
  ...props
}: ComponentProps<'th'> & {
  sortable?: boolean;
  sortDirection?: 'asc' | 'desc' | null;
  onSort?: () => void;
  align?: 'left' | 'right';
}) {
  const content = (
    <span className="inline-flex items-center gap-1">
      {children}
      {sortable ? (
        sortDirection === 'asc' ? (
          <ArrowUp className="size-3 text-ink-secondary" strokeWidth={2} aria-hidden />
        ) : sortDirection === 'desc' ? (
          <ArrowDown className="size-3 text-ink-secondary" strokeWidth={2} aria-hidden />
        ) : (
          <ChevronsUpDown
            className="size-3 text-ink-disabled opacity-0 group-hover:opacity-100"
            strokeWidth={2}
            aria-hidden
          />
        )
      ) : null}
    </span>
  );

  return (
    <th
      scope="col"
      aria-sort={
        sortable
          ? sortDirection === 'asc'
            ? 'ascending'
            : sortDirection === 'desc'
              ? 'descending'
              : 'none'
          : undefined
      }
      className={cn(
        'h-10 px-4 text-caption font-medium whitespace-nowrap text-ink-tertiary',
        align === 'right' ? 'text-right' : 'text-left',
        sortable && 'group',
        className,
      )}
      {...props}
    >
      {sortable ? (
        <button
          type="button"
          onClick={onSort}
          className="inline-flex items-center gap-1 rounded-sm text-inherit hover:text-ink"
        >
          {content}
        </button>
      ) : (
        content
      )}
    </th>
  );
}

export function TD({
  align = 'left',
  className,
  ...props
}: ComponentProps<'td'> & { align?: 'left' | 'right' }) {
  return (
    <td
      className={cn(
        'h-11 px-4 text-small text-ink-secondary',
        align === 'right' ? 'text-right tabular' : 'text-left',
        className,
      )}
      {...props}
    />
  );
}
