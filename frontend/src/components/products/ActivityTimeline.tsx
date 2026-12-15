import {
  Archive,
  Bot,
  CalendarCheck2,
  CalendarClock,
  CircleDot,
  Mail,
  MessageSquarePlus,
  Sparkles,
  UserRound,
  Workflow,
} from 'lucide-react';
import type { Activity } from '@/types/api';
import { formatDateTime, formatRelative } from '@/utils/format';
import { cn } from '@/utils/cn';

const icons: Partial<Record<Activity['type'], typeof CircleDot>> = {
  lead_created: CircleDot,
  lead_updated: UserRound,
  status_changed: CircleDot,
  priority_changed: CircleDot,
  owner_changed: UserRound,
  note_added: MessageSquarePlus,
  note_updated: MessageSquarePlus,
  note_deleted: MessageSquarePlus,
  follow_up_scheduled: CalendarClock,
  follow_up_rescheduled: CalendarClock,
  follow_up_completed: CalendarCheck2,
  follow_up_cancelled: CalendarClock,
  automation_run: Workflow,
  notification_sent: Mail,
  notification_failed: Mail,
  ai_suggestion_generated: Sparkles,
  ai_suggestion_applied: Sparkles,
  lead_archived: Archive,
  lead_restored: Archive,
  duplicate_enquiry: CircleDot,
};

export function ActivityTimeline({
  activities,
  emptyLabel = 'No activity yet.',
  limit,
}: {
  activities: Activity[];
  emptyLabel?: string;
  limit?: number;
}) {
  const items = limit ? activities.slice(0, limit) : activities;

  if (items.length === 0) {
    return <p className="py-6 text-center text-small text-ink-tertiary">{emptyLabel}</p>;
  }

  return (
    <ol className="space-y-0">
      {items.map((activity, index) => {
        const Icon = icons[activity.type] ?? CircleDot;
        const actorIcon = activity.actor.type === 'automation' || activity.actor.type === 'ai';
        return (
          <li key={activity.id} className="flex gap-3">
            <div className="flex flex-col items-center">
              <span
                className={cn(
                  'flex size-7 shrink-0 items-center justify-center rounded-full border',
                  actorIcon
                    ? 'border-accent-100 bg-accent-50 text-accent-600'
                    : 'border-border bg-surface-subtle text-ink-tertiary',
                )}
              >
                <Icon className="size-3.5" strokeWidth={1.75} aria-hidden />
              </span>
              {index < items.length - 1 ? (
                <span className="my-1 w-px flex-1 bg-border" aria-hidden />
              ) : null}
            </div>
            <div className={cn('min-w-0 flex-1', index < items.length - 1 ? 'pb-4' : 'pb-1')}>
              <p className="text-small text-ink">{activity.summary}</p>
              <p className="mt-0.5 text-caption text-ink-tertiary">
                {activity.actor.type === 'ai'
                  ? 'AI (demo fixture)'
                  : activity.actor.type === 'automation'
                    ? activity.actor.label
                    : activity.actor.label}{' '}
                ·{' '}
                <time dateTime={activity.created_at} title={formatDateTime(activity.created_at)}>
                  {formatRelative(activity.created_at)}
                </time>
              </p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}

export function ActorBadge({ activity }: { activity: Activity }) {
  const Icon =
    activity.actor.type === 'ai' ? Bot : activity.actor.type === 'automation' ? Workflow : UserRound;
  return (
    <span className="inline-flex items-center gap-1 text-caption text-ink-tertiary">
      <Icon className="size-3" strokeWidth={1.75} aria-hidden />
      {activity.actor.label}
    </span>
  );
}
