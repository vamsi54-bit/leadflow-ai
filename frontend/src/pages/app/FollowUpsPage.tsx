import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  CalendarCheck2,
  CalendarClock,
  Check,
  CircleAlert,
  MoreHorizontal,
  RotateCcw,
  X,
} from 'lucide-react';
import { PageHeader } from '@/components/products/PageHeader';
import { Notice } from '@/components/products/Notice';
import { QueryError } from '@/components/products/QueryError';
import { FollowUpDialog } from '@/components/products/FollowUpDialog';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Select } from '@/components/ui/Select';
import { DropdownMenu } from '@/components/ui/DropdownMenu';
import { Dialog } from '@/components/ui/Dialog';
import { EmptyState } from '@/components/ui/EmptyState';
import { SkeletonTable } from '@/components/ui/Skeleton';
import { Pagination } from '@/components/ui/Pagination';
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/Table';
import { useToast } from '@/components/ui/toast-context';
import { useAsync } from '@/hooks/useAsync';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { api, errorMessage } from '@/services';
import { FOLLOW_UP_STATUS_LABELS } from '@/config/domain';
import type { FollowUp, FollowUpScope } from '@/types/api';
import { formatDateTime, formatRelative } from '@/utils/format';
import { cn } from '@/utils/cn';

const SCOPES: Array<{ value: FollowUpScope; label: string }> = [
  { value: 'all', label: 'All' },
  { value: 'today', label: 'Today' },
  { value: 'overdue', label: 'Overdue' },
  { value: 'upcoming', label: 'Upcoming' },
  { value: 'completed', label: 'Completed' },
];

const PAGE_SIZE = 10;

const statusTone = {
  pending: 'warning',
  completed: 'success',
  cancelled: 'neutral',
} as const;

export function FollowUpsPage() {
  useDocumentTitle('Follow-ups');
  const { toast } = useToast();
  const [params, setParams] = useSearchParams();
  const scope = (params.get('scope') ?? 'today') as FollowUpScope;
  const owner = params.get('owner') ?? '';
  const page = Math.max(1, Number(params.get('page') ?? '1') || 1);

  const [rescheduling, setRescheduling] = useState<FollowUp | null>(null);
  const [cancelling, setCancelling] = useState<FollowUp | null>(null);
  const [cancelBusy, setCancelBusy] = useState(false);
  const [actionBusy, setActionBusy] = useState<string | null>(null);

  const followUps = useAsync(
    () =>
      api.followUps.list({
        scope,
        assigned_to: owner || undefined,
        page,
        page_size: PAGE_SIZE,
        sort: scope === 'completed' ? 'due_at:desc' : 'due_at:asc',
      }),
    [scope, owner, page],
  );
  const owners = useAsync(() => api.meta.owners(), []);

  const patch = (updates: Record<string, string | null>) => {
    setParams((previous) => {
      const next = new URLSearchParams(previous);
      Object.entries(updates).forEach(([key, value]) => {
        if (value === null || value === '') next.delete(key);
        else next.set(key, value);
      });
      return next;
    });
  };

  const items = followUps.data?.items ?? [];
  const counts = followUps.data?.counts;
  const total = followUps.data?.total ?? 0;
  const totalPages = followUps.data?.total_pages ?? 0;

  const complete = async (followUp: FollowUp) => {
    setActionBusy(followUp.id);
    try {
      await api.followUps.complete(followUp.id);
      toast({
        tone: 'success',
        title: 'Follow-up completed',
        description: followUp.lead_name ?? undefined,
      });
      followUps.refresh();
    } catch (error) {
      toast({ tone: 'error', title: 'Could not complete follow-up', description: errorMessage(error) });
    } finally {
      setActionBusy(null);
    }
  };

  const reopen = async (followUp: FollowUp) => {
    setActionBusy(followUp.id);
    try {
      await api.followUps.reopen(followUp.id);
      toast({ tone: 'success', title: 'Follow-up reopened' });
      followUps.refresh();
    } catch (error) {
      toast({ tone: 'error', title: 'Could not reopen follow-up', description: errorMessage(error) });
    } finally {
      setActionBusy(null);
    }
  };

  const cancel = async () => {
    if (!cancelling) return;
    setCancelBusy(true);
    try {
      await api.followUps.cancel(cancelling.id);
      setCancelling(null);
      toast({ tone: 'success', title: 'Follow-up cancelled' });
      followUps.refresh();
    } catch (error) {
      toast({ tone: 'error', title: 'Could not cancel follow-up', description: errorMessage(error) });
    } finally {
      setCancelBusy(false);
    }
  };

  const countFor = (value: FollowUpScope): number | null => {
    if (!counts) return null;
    if (value === 'all') return null;
    return counts[value];
  };

  const emptyCopy: Record<FollowUpScope, { title: string; description: string }> = {
    all: {
      title: 'No follow-ups yet',
      description: 'Schedule a follow-up from any lead to see it here.',
    },
    today: {
      title: 'Nothing due today',
      description: 'The day is clear. Upcoming follow-ups are waiting in their own tab.',
    },
    overdue: {
      title: 'No overdue follow-ups',
      description: 'Every pending follow-up is still inside its due date.',
    },
    upcoming: {
      title: 'Nothing scheduled ahead',
      description: 'Schedule the next call from a lead so the pipeline keeps moving.',
    },
    completed: {
      title: 'No completed follow-ups',
      description: 'Completed calls and messages will be listed here for reference.',
    },
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="Follow-ups"
        description="Work the day by due date, not by whichever lead was created last."
        actions={
          <Select
            aria-label="Filter follow-ups by owner"
            className="w-full sm:w-auto"
            options={[
              { value: '', label: 'All owners' },
              ...(owners.data ?? []).map((item) => ({ value: item.id, label: item.name })),
            ]}
            value={owner}
            onChange={(event) => patch({ owner: event.target.value || null, page: null })}
          />
        }
      />

      {counts && counts.overdue > 0 && scope !== 'overdue' && scope !== 'completed' ? (
        <Notice
          tone="warning"
          title={`${counts.overdue} ${counts.overdue === 1 ? 'follow-up is' : 'follow-ups are'} overdue`}
          action={
            <Button
              variant="secondary"
              size="sm"
              onClick={() => patch({ scope: 'overdue', page: null })}
            >
              Show overdue
            </Button>
          }
        >
          Overdue means still pending after the end of the due day in the workspace timezone.
        </Notice>
      ) : null}

      <Card>
        <div className="border-b border-border px-3 pt-2 sm:px-4">
          <div className="flex gap-1 overflow-x-auto" role="group" aria-label="Follow-up scope">
            {SCOPES.map((item) => {
              const count = countFor(item.value);
              const active = scope === item.value;
              return (
                <button
                  key={item.value}
                  type="button"
                  aria-pressed={active}
                  onClick={() => patch({ scope: item.value, page: null })}
                  className={cn(
                    'relative flex shrink-0 items-center gap-1.5 border-b-2 px-2.5 py-2.5 text-small transition-colors',
                    active
                      ? 'border-accent-500 font-medium text-ink'
                      : 'border-transparent text-ink-tertiary hover:text-ink',
                  )}
                >
                  {item.label}
                  {count !== null && count > 0 ? (
                    <span
                      className={cn(
                        'rounded-full px-1.5 text-caption tabular',
                        item.value === 'overdue'
                          ? 'bg-danger-50 text-danger-700'
                          : 'bg-surface-sunken text-ink-tertiary',
                      )}
                    >
                      {count}
                    </span>
                  ) : null}
                </button>
              );
            })}
          </div>
        </div>

        {followUps.loading && !followUps.data ? (
          <SkeletonTable rows={8} />
        ) : followUps.error ? (
          <QueryError error={followUps.error} onRetry={followUps.refresh} />
        ) : items.length === 0 ? (
          <EmptyState
            icon={scope === 'completed' ? <CalendarCheck2 /> : <CalendarClock />}
            title={emptyCopy[scope].title}
            description={emptyCopy[scope].description}
            action={
              scope !== 'all' ? (
                <Button variant="secondary" size="sm" onClick={() => patch({ scope: 'all', page: null })}>
                  View all follow-ups
                </Button>
              ) : (
                <Button variant="secondary" size="sm" onClick={() => patch({ scope: 'today', page: null })}>
                  View today
                </Button>
              )
            }
          />
        ) : (
          <>
            <div className="hidden md:block">
              <Table>
                <THead>
                  <TR>
                    <TH>Lead</TH>
                    <TH>Notes</TH>
                    <TH>Due</TH>
                    <TH>Owner</TH>
                    <TH>Status</TH>
                    <TH className="w-12">
                      <span className="sr-only">Actions</span>
                    </TH>
                  </TR>
                </THead>
                <TBody>
                  {items.map((followUp) => (
                    <TR
                      key={followUp.id}
                      className={cn(
                        followUp.is_overdue && 'bg-danger-50/40 hover:bg-danger-50/60',
                      )}
                    >
                      <TD>
                        <Link
                          to={`/app/leads/${followUp.lead_id}`}
                          className="font-medium text-ink hover:text-accent-700"
                        >
                          {followUp.lead_name}
                        </Link>
                      </TD>
                      <TD>
                        <span className="line-clamp-2 max-w-[280px] text-ink-secondary">
                          {followUp.notes ?? 'No notes'}
                        </span>
                      </TD>
                      <TD>
                        <div className="flex flex-col">
                          <span
                            className={cn(
                              'text-small',
                              followUp.is_overdue ? 'font-medium text-danger-600' : 'text-ink',
                            )}
                          >
                            {formatDateTime(followUp.due_at)}
                          </span>
                          {followUp.status === 'pending' ? (
                            <span className="text-caption text-ink-tertiary">
                              {followUp.is_overdue ? 'Overdue' : formatRelative(followUp.due_at)}
                            </span>
                          ) : null}
                        </div>
                      </TD>
                      <TD>{followUp.assigned_to_name}</TD>
                      <TD>
                        <Badge tone={statusTone[followUp.status]}>
                          {FOLLOW_UP_STATUS_LABELS[followUp.status]}
                        </Badge>
                      </TD>
                      <TD>
                        {followUp.status === 'pending' ? (
                          <DropdownMenu
                            label={`Actions for follow-up with ${followUp.lead_name}`}
                            items={[
                              {
                                label: 'Complete',
                                icon: <Check />,
                                onSelect: () => void complete(followUp),
                              },
                              {
                                label: 'Reschedule',
                                icon: <CalendarClock />,
                                onSelect: () => setRescheduling(followUp),
                              },
                              {
                                label: 'Cancel',
                                icon: <X />,
                                destructive: true,
                                onSelect: () => setCancelling(followUp),
                              },
                            ]}
                            trigger={
                              <span className="inline-flex size-8 items-center justify-center rounded-md text-ink-tertiary hover:bg-surface-sunken hover:text-ink">
                                <MoreHorizontal className="size-4" strokeWidth={1.75} aria-hidden />
                              </span>
                            }
                          />
                        ) : followUp.status === 'completed' ? (
                          <Button
                            variant="ghost"
                            size="sm"
                            loading={actionBusy === followUp.id}
                            onClick={() => void reopen(followUp)}
                          >
                            <RotateCcw className="size-3.5" strokeWidth={1.75} aria-hidden />
                            Reopen
                          </Button>
                        ) : (
                          <span className="text-caption text-ink-tertiary">—</span>
                        )}
                      </TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            </div>

            <ul className="divide-y divide-border md:hidden">
              {items.map((followUp) => (
                <li
                  key={followUp.id}
                  className={cn('p-4', followUp.is_overdue && 'border-l-2 border-danger-600 bg-danger-50/40')}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <Link
                        to={`/app/leads/${followUp.lead_id}`}
                        className="block truncate text-body font-medium text-ink hover:text-accent-700"
                      >
                        {followUp.lead_name}
                      </Link>
                      <p className="mt-0.5 text-caption text-ink-tertiary">
                        {formatDateTime(followUp.due_at)} · {followUp.assigned_to_name}
                      </p>
                    </div>
                    <Badge tone={statusTone[followUp.status]}>
                      {FOLLOW_UP_STATUS_LABELS[followUp.status]}
                    </Badge>
                  </div>
                  {followUp.notes ? (
                    <p className="mt-2 text-small text-ink-secondary">{followUp.notes}</p>
                  ) : null}
                  {followUp.is_overdue ? (
                    <p className="mt-1.5 inline-flex items-center gap-1 text-caption font-medium text-danger-600">
                      <CircleAlert className="size-3" strokeWidth={2} aria-hidden />
                      Overdue
                    </p>
                  ) : null}
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {followUp.status === 'pending' ? (
                      <>
                        <Button
                          size="sm"
                          loading={actionBusy === followUp.id}
                          onClick={() => void complete(followUp)}
                        >
                          <Check className="size-3.5" strokeWidth={2} aria-hidden />
                          Complete
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => setRescheduling(followUp)}
                        >
                          Reschedule
                        </Button>
                        <Button variant="ghost" size="sm" onClick={() => setCancelling(followUp)}>
                          Cancel
                        </Button>
                      </>
                    ) : followUp.status === 'completed' ? (
                      <Button
                        variant="secondary"
                        size="sm"
                        loading={actionBusy === followUp.id}
                        onClick={() => void reopen(followUp)}
                      >
                        <RotateCcw className="size-3.5" strokeWidth={1.75} aria-hidden />
                        Reopen
                      </Button>
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>

            <div className="flex flex-col gap-3 border-t border-border px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-caption text-ink-tertiary tabular">
                {total} {total === 1 ? 'follow-up' : 'follow-ups'} in this view
              </p>
              <Pagination
                page={page}
                totalPages={totalPages}
                onPageChange={(next) => patch({ page: String(next) })}
              />
            </div>
          </>
        )}
      </Card>

      {rescheduling ? (
        <FollowUpDialog
          open={Boolean(rescheduling)}
          onClose={() => setRescheduling(null)}
          lead={{
            id: rescheduling.lead_id,
            name: rescheduling.lead_name ?? 'Lead',
            owner_id: rescheduling.assigned_to,
          }}
          existing={rescheduling}
          owners={owners.data ?? []}
          onSaved={() => followUps.refresh()}
        />
      ) : null}

      <Dialog
        open={Boolean(cancelling)}
        onClose={() => setCancelling(null)}
        title="Cancel this follow-up?"
        description={
          cancelling
            ? `${cancelling.lead_name} · due ${formatDateTime(cancelling.due_at)}`
            : undefined
        }
        footer={
          <>
            <Button variant="ghost" onClick={() => setCancelling(null)} disabled={cancelBusy}>
              Keep it
            </Button>
            <Button variant="danger" onClick={() => void cancel()} loading={cancelBusy}>
              Cancel follow-up
            </Button>
          </>
        }
      >
        <p className="text-small text-ink-secondary">
          Cancelling removes it from pending work. A new follow-up can be scheduled afterwards.
        </p>
      </Dialog>
    </div>
  );
}
