import type { ReactNode } from 'react';
import { cn } from '@/utils/cn';

export type BadgeTone = 'accent' | 'neutral' | 'success' | 'warning' | 'danger';

const tones: Record<BadgeTone, { shell: string; dot: string }> = {
  accent: { shell: 'bg-accent-50 text-accent-700 border-accent-100', dot: 'bg-accent-500' },
  neutral: { shell: 'bg-surface-sunken text-ink-secondary border-border', dot: 'bg-ink-tertiary' },
  success: {
    shell: 'bg-success-50 text-success-700 border-success-100',
    dot: 'bg-success-600',
  },
  warning: {
    shell: 'bg-warning-50 text-warning-700 border-warning-100',
    dot: 'bg-warning-600',
  },
  danger: { shell: 'bg-danger-50 text-danger-700 border-danger-100', dot: 'bg-danger-600' },
};

export function Badge({
  tone = 'neutral',
  dot = false,
  className,
  children,
}: {
  tone?: BadgeTone;
  dot?: boolean;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span
      className={cn(
        'inline-flex h-5 items-center gap-1.5 rounded-full border px-2 text-caption font-medium whitespace-nowrap',
        tones[tone].shell,
        className,
      )}
    >
      {dot ? (
        <span className={cn('size-1.5 rounded-full', tones[tone].dot)} aria-hidden />
      ) : null}
      {children}
    </span>
  );
}

export type LeadStatus =
  | 'new'
  | 'contacted'
  | 'qualified'
  | 'converted'
  | 'lost'
  | 'archived';

const statusConfig: Record<LeadStatus, { label: string; tone: BadgeTone; dot: boolean }> = {
  new: { label: 'New', tone: 'accent', dot: true },
  contacted: { label: 'Contacted', tone: 'neutral', dot: false },
  qualified: { label: 'Qualified', tone: 'warning', dot: true },
  converted: { label: 'Converted', tone: 'success', dot: true },
  lost: { label: 'Lost', tone: 'danger', dot: false },
  archived: { label: 'Archived', tone: 'neutral', dot: false },
};

export function StatusBadge({
  status,
  className,
}: {
  status: LeadStatus;
  className?: string;
}) {
  const config = statusConfig[status];
  return (
    <Badge tone={config.tone} dot={config.dot} className={className}>
      {config.label}
    </Badge>
  );
}

export type LeadPriority = 'low' | 'medium' | 'high' | 'urgent';

const priorityConfig: Record<LeadPriority, { label: string; tone: BadgeTone }> = {
  low: { label: 'Low', tone: 'neutral' },
  medium: { label: 'Medium', tone: 'neutral' },
  high: { label: 'High', tone: 'warning' },
  urgent: { label: 'Urgent', tone: 'danger' },
};

export function PriorityBadge({
  priority,
  className,
}: {
  priority: LeadPriority;
  className?: string;
}) {
  const config = priorityConfig[priority];
  return (
    <Badge tone={config.tone} dot={priority !== 'low'} className={className}>
      {config.label}
    </Badge>
  );
}
