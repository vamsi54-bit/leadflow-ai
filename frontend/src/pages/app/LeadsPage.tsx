import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  Archive,
  ArrowUpDown,
  CheckCircle2,
  FilterX,
  MoreHorizontal,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  Trash2,
  Users,
} from 'lucide-react';
import { PageHeader } from '@/components/products/PageHeader';
import { QueryError } from '@/components/products/QueryError';
import { LeadFormDialog } from '@/components/products/LeadFormDialog';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Select } from '@/components/ui/Select';
import { Badge, PriorityBadge, StatusBadge } from '@/components/ui/Badge';
import { Checkbox } from '@/components/ui/Checkbox';
import { DropdownMenu } from '@/components/ui/DropdownMenu';
import { Dialog } from '@/components/ui/Dialog';
import { EmptyState } from '@/components/ui/EmptyState';
import { SkeletonTable } from '@/components/ui/Skeleton';
import { Pagination } from '@/components/ui/Pagination';
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/Table';
import { useToast } from '@/components/ui/toast-context';
import { useAsync } from '@/hooks/useAsync';
import { useDebouncedValue } from '@/hooks/useDebouncedValue';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { api, errorMessage } from '@/services';
import {
  LEAD_PRIORITY_OPTIONS,
  LEAD_SOURCE_LABELS,
  LEAD_SOURCE_OPTIONS,
  LEAD_STATUS_LABELS,
  LEAD_STATUS_OPTIONS,
} from '@/config/domain';
import type { BulkAction, Lead, LeadPriority, LeadSource, LeadStatus } from '@/types/api';
import { formatDate, formatDateTime, initials } from '@/utils/format';
import { startOfDay } from '@/utils/format';
import { cn } from '@/utils/cn';

const PAGE_SIZE = 10;

type SortState = { field: string; direction: 'asc' | 'desc' };

function parseSort(value: string): SortState {
  const [field, direction] = value.split(':');
  return {
    field: field || 'created_at',
    direction: direction === 'asc' ? 'asc' : 'desc',
  };
}

const SORT_OPTIONS = [
  { value: 'created_at:desc', label: 'Newest enquiry' },
  { value: 'created_at:asc', label: 'Oldest enquiry' },
  { value: 'last_activity_at:desc', label: 'Recently active' },
  { value: 'name:asc', label: 'Name A–Z' },
  { value: 'priority:desc', label: 'Priority high to low' },
];

export function LeadsPage() {
  useDocumentTitle('Leads');
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const { toast } = useToast();

  const urlQ = params.get('q') ?? '';
  const status = (params.get('status') ?? '') as LeadStatus | '';
  const priority = (params.get('priority') ?? '') as LeadPriority | '';
  const source = (params.get('source') ?? '') as LeadSource | '';
  const owner = params.get('owner') ?? '';
  const followUps = params.get('followups') ?? '';
  const sortParam = params.get('sort') ?? 'created_at:desc';
  const page = Math.max(1, Number(params.get('page') ?? '1') || 1);
  const sort = parseSort(sortParam);

  const [search, setSearch] = useState(urlQ);
  const debouncedSearch = useDebouncedValue(search, 300);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [editing, setEditing] = useState<Lead | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [deleting, setDeleting] = useState<Lead | null>(null);
  const [deletingBusy, setDeletingBusy] = useState(false);
  const [bulk, setBulk] = useState<{
    action: 'set_status' | 'set_priority' | 'assign';
  } | null>(null);
  const [bulkValue, setBulkValue] = useState('');
  const [bulkBusy, setBulkBusy] = useState(false);

  const patch = (updates: Record<string, string | null>, replace = false) => {
    setParams(
      (previous) => {
        const next = new URLSearchParams(previous);
        Object.entries(updates).forEach(([key, value]) => {
          if (value === null || value === '') next.delete(key);
          else next.set(key, value);
        });
        return next;
      },
      { replace },
    );
  };

  const resetToFirstPage = (updates: Record<string, string | null>) =>
    patch({ ...updates, page: null });

  useEffect(() => {
    setSearch(urlQ);
  }, [urlQ]);

  useEffect(() => {
    if (debouncedSearch === urlQ) return;
    patch({ q: debouncedSearch || null, page: null }, true);
    // `patch` is intentionally omitted: it closes over the setter only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch, urlQ]);

  const filterKey = `${urlQ}|${status}|${priority}|${source}|${owner}|${followUps}|${page}|${sortParam}`;

  const leads = useAsync(
    () =>
      api.leads.list({
        q: urlQ || undefined,
        status: status ? [status] : undefined,
        priority: priority ? [priority] : undefined,
        source: source ? [source] : undefined,
        owner_id: owner || undefined,
        has_follow_up:
          followUps === 'with' ? true : followUps === 'without' ? false : undefined,
        sort: sortParam,
        page,
        page_size: PAGE_SIZE,
      }),
    [filterKey],
  );

  const owners = useAsync(() => api.meta.owners(), []);

  useEffect(() => {
    setSelected(new Set());
  }, [filterKey]);

  const items = leads.data?.items ?? [];
  const allSelected = items.length > 0 && items.every((lead) => selected.has(lead.id));
  const someSelected = selected.size > 0;

  const activeFilters = useMemo(() => {
    const chips: Array<{ key: string; label: string; clear: () => void }> = [];
    if (status) {
      chips.push({
        key: 'status',
        label: LEAD_STATUS_LABELS[status],
        clear: () => resetToFirstPage({ status: null }),
      });
    }
    if (priority) {
      chips.push({
        key: 'priority',
        label: `${priority[0].toUpperCase()}${priority.slice(1)} priority`,
        clear: () => resetToFirstPage({ priority: null }),
      });
    }
    if (source) {
      chips.push({
        key: 'source',
        label: LEAD_SOURCE_LABELS[source],
        clear: () => resetToFirstPage({ source: null }),
      });
    }
    if (owner) {
      const name = owners.data?.find((item) => item.id === owner)?.name ?? 'Owner';
      chips.push({
        key: 'owner',
        label: name,
        clear: () => resetToFirstPage({ owner: null }),
      });
    }
    if (followUps) {
      chips.push({
        key: 'followups',
        label: followUps === 'with' ? 'Has a follow-up' : 'No follow-up',
        clear: () => resetToFirstPage({ followups: null }),
      });
    }
    return chips;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, priority, source, owner, followUps, owners.data]);

  const clearFilters = () => patch({ q: null, status: null, priority: null, source: null, owner: null, followups: null, page: null });

  const toggleAll = () => {
    if (allSelected) setSelected(new Set());
    else setSelected(new Set(items.map((lead) => lead.id)));
  };

  const toggleOne = (id: string) => {
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const afterMutation = () => {
    leads.refresh();
    owners.refresh();
  };

  const applyBulk = async (
    ids: string[],
    action: BulkAction,
    value?: string | null,
  ) => {
    if (ids.length === 0) return;
    try {
      const result = await api.leads.bulk(ids, action, value);
      const skipped = result.skipped.length;
      toast({
        tone: 'success',
        title: `${result.updated} ${result.updated === 1 ? 'lead' : 'leads'} updated`,
        description: skipped
          ? `${skipped} skipped — the pipeline state did not allow the change.`
          : undefined,
      });
      setSelected(new Set());
      setBulk(null);
      afterMutation();
    } catch (error) {
      toast({ tone: 'error', title: 'Bulk update failed', description: errorMessage(error) });
    }
  };

  const runBulk = (action: BulkAction, value?: string | null) =>
    applyBulk([...selected], action, value);

  const confirmDelete = async () => {
    if (!deleting) return;
    setDeletingBusy(true);
    try {
      await api.leads.remove(deleting.id);
      toast({ tone: 'success', title: 'Lead deleted', description: deleting.name });
      setDeleting(null);
      if (items.length === 1 && page > 1) {
        patch({ page: String(page - 1) }, true);
      } else {
        afterMutation();
      }
    } catch (error) {
      toast({ tone: 'error', title: 'Could not delete lead', description: errorMessage(error) });
    } finally {
      setDeletingBusy(false);
    }
  };

  const onSort = (field: string) => {
    if (sort.field === field) {
      patch({ sort: `${field}:${sort.direction === 'asc' ? 'desc' : 'asc'}`, page: null });
    } else {
      patch({ sort: `${field}:${field === 'name' ? 'asc' : 'desc'}`, page: null });
    }
  };

  const sortDirection = (field: string) => (sort.field === field ? sort.direction : null);

  const total = leads.data?.total ?? 0;
  const totalPages = leads.data?.total_pages ?? 0;
  const first = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const last = Math.min(page * PAGE_SIZE, total);
  const hasFilters = Boolean(urlQ || status || priority || source || owner || followUps);

  const rowActions = (lead: Lead) => [
    {
      label: 'Open lead',
      icon: <Users />,
      onSelect: () => navigate(`/app/leads/${lead.id}`),
    },
    {
      label: 'Edit lead',
      icon: <Pencil />,
      onSelect: () => {
        setEditing(lead);
        setFormOpen(true);
      },
    },
    {
      label: lead.status === 'archived' ? 'Restore lead' : 'Archive lead',
      icon: lead.status === 'archived' ? <RotateCcw /> : <Archive />,
      onSelect: () =>
        void applyBulk(
          [lead.id],
          lead.status === 'archived' ? 'restore' : 'archive',
          null,
        ),
    },
    { type: 'separator' as const },
    {
      label: 'Delete lead',
      icon: <Trash2 />,
      destructive: true,
      onSelect: () => setDeleting(lead),
    },
  ];

  const ownersById = new Map((owners.data ?? []).map((item) => [item.id, item]));

  return (
    <div className="space-y-4">
      <PageHeader
        title="Leads"
        description="Every enquiry in one list — search, filter and choose what happens next."
        actions={
          <Button
            onClick={() => {
              setEditing(null);
              setFormOpen(true);
            }}
            disabled={!owners.data}
            size="sm"
          >
            <Plus className="size-3.5" strokeWidth={2} aria-hidden />
            Add lead
          </Button>
        }
      />

      <Card>
        <div className="space-y-3 border-b border-border p-3 sm:p-4">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <div className="relative w-full sm:max-w-xs">
              <Search
                className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-ink-tertiary"
                strokeWidth={1.75}
                aria-hidden
              />
              <Input
                aria-label="Search leads"
                placeholder="Search name, email, phone or course"
                value={search}
                className="pl-9"
                onChange={(event) => setSearch(event.target.value)}
              />
            </div>
            <div className="flex items-center gap-2 sm:ml-auto">
              <div className="hidden items-center gap-1 text-caption text-ink-tertiary md:flex">
                <ArrowUpDown className="size-3.5" strokeWidth={1.75} aria-hidden />
                Sort
              </div>
              <Select
                aria-label="Sort leads"
                className="w-full sm:w-auto"
                options={SORT_OPTIONS}
                value={sortParam}
                onChange={(event) => patch({ sort: event.target.value, page: null })}
              />
              {hasFilters ? (
                <Button variant="ghost" size="sm" onClick={clearFilters}>
                  <FilterX className="size-3.5" strokeWidth={1.75} aria-hidden />
                  Clear
                </Button>
              ) : null}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 lg:grid-cols-5">
            <Select
              aria-label="Filter by status"
              options={[{ value: '', label: 'Any status' }, ...LEAD_STATUS_OPTIONS]}
              value={status}
              onChange={(event) =>
                resetToFirstPage({ status: event.target.value || null })
              }
            />
            <Select
              aria-label="Filter by priority"
              options={[{ value: '', label: 'Any priority' }, ...LEAD_PRIORITY_OPTIONS]}
              value={priority}
              onChange={(event) =>
                resetToFirstPage({ priority: event.target.value || null })
              }
            />
            <Select
              aria-label="Filter by source"
              options={[{ value: '', label: 'Any source' }, ...LEAD_SOURCE_OPTIONS]}
              value={source}
              onChange={(event) => resetToFirstPage({ source: event.target.value || null })}
            />
            <Select
              aria-label="Filter by owner"
              options={[
                { value: '', label: 'Any owner' },
                ...(owners.data ?? []).map((item) => ({ value: item.id, label: item.name })),
              ]}
              value={owner}
              onChange={(event) => resetToFirstPage({ owner: event.target.value || null })}
            />
            <Select
              aria-label="Filter by follow-up"
              options={[
                { value: '', label: 'Any follow-up' },
                { value: 'with', label: 'Has a follow-up' },
                { value: 'without', label: 'No follow-up' },
              ]}
              value={followUps}
              onChange={(event) =>
                resetToFirstPage({ followups: event.target.value || null })
              }
            />
          </div>

          {activeFilters.length > 0 ? (
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-caption text-ink-tertiary">Filters:</span>
              {activeFilters.map((chip) => (
                <button
                  key={chip.key}
                  type="button"
                  onClick={chip.clear}
                  className="inline-flex items-center gap-1 rounded-full border border-border bg-surface px-2 py-0.5 text-caption text-ink-secondary transition-colors hover:border-border-strong hover:bg-surface-subtle"
                  aria-label={`Remove filter: ${chip.label}`}
                >
                  {chip.label}
                  <span aria-hidden className="text-ink-tertiary">
                    ×
                  </span>
                </button>
              ))}
            </div>
          ) : null}
        </div>

        {someSelected ? (
          <div className="flex flex-wrap items-center gap-2 border-b border-accent-100 bg-accent-50 px-3 py-2 sm:px-4">
            <p className="mr-1 text-small font-medium text-accent-700">
              {selected.size} selected
            </p>
            <Button variant="secondary" size="sm" onClick={() => void runBulk('archive')}>
              <Archive className="size-3.5" strokeWidth={1.75} aria-hidden />
              Archive
            </Button>
            <Button variant="secondary" size="sm" onClick={() => void runBulk('restore')}>
              <RotateCcw className="size-3.5" strokeWidth={1.75} aria-hidden />
              Restore
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setBulkValue('');
                setBulk({ action: 'set_status' });
              }}
            >
              Set status
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setBulkValue('');
                setBulk({ action: 'set_priority' });
              }}
            >
              Set priority
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setBulkValue('');
                setBulk({ action: 'assign' });
              }}
            >
              Assign owner
            </Button>
            <Button
              variant="ghost"
              size="sm"
              className="ml-auto"
              onClick={() => setSelected(new Set())}
            >
              Clear selection
            </Button>
          </div>
        ) : null}

        {leads.loading && !leads.data ? (
          <SkeletonTable rows={8} />
        ) : leads.error ? (
          <QueryError error={leads.error} onRetry={leads.refresh} />
        ) : items.length === 0 ? (
          <EmptyState
            icon={<Users />}
            title={hasFilters ? 'No leads match these filters' : 'No leads yet'}
            description={
              hasFilters
                ? 'Try a different search, or clear the filters to see the full list.'
                : 'Add the first enquiry to start a pipeline.'
            }
            action={
              hasFilters ? (
                <Button variant="secondary" size="sm" onClick={clearFilters}>
                  Clear filters
                </Button>
              ) : (
                <Button
                  size="sm"
                  onClick={() => {
                    setEditing(null);
                    setFormOpen(true);
                  }}
                  disabled={!owners.data}
                >
                  Add a lead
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
                    <TH className="w-10 pl-4">
                      <input
                        type="checkbox"
                        aria-label="Select all leads on this page"
                        checked={allSelected}
                        onChange={toggleAll}
                        className="size-4 accent-accent-500"
                      />
                    </TH>
                    <TH sortable sortDirection={sortDirection('name')} onSort={() => onSort('name')}>
                      Lead
                    </TH>
                    <TH>Status</TH>
                    <TH sortable sortDirection={sortDirection('priority')} onSort={() => onSort('priority')}>
                      Priority
                    </TH>
                    <TH>Owner</TH>
                    <TH sortable sortDirection={sortDirection('last_activity_at')} onSort={() => onSort('last_activity_at')}>
                      Last activity
                    </TH>
                    <TH>Next follow-up</TH>
                    <TH sortable sortDirection={sortDirection('created_at')} onSort={() => onSort('created_at')}>
                      Created
                    </TH>
                    <TH className="w-12">
                      <span className="sr-only">Actions</span>
                    </TH>
                  </TR>
                </THead>
                <TBody>
                  {items.map((lead) => {
                    const isSelected = selected.has(lead.id);
                    const overdue =
                      lead.next_follow_up_at &&
                      new Date(lead.next_follow_up_at) < startOfDay();
                    return (
                      <TR key={lead.id} selected={isSelected} interactive>
                        <TD className="pl-4">
                          <input
                            type="checkbox"
                            aria-label={`Select ${lead.name}`}
                            checked={isSelected}
                            onChange={() => toggleOne(lead.id)}
                            className="size-4 accent-accent-500"
                          />
                        </TD>
                        <TD>
                          <div className="flex items-center gap-2.5">
                            <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-surface-sunken text-[10px] font-medium text-ink-secondary">
                              {initials(lead.name)}
                            </span>
                            <div className="min-w-0">
                              <Link
                                to={`/app/leads/${lead.id}`}
                                className="block truncate font-medium text-ink hover:text-accent-700"
                              >
                                {lead.name}
                              </Link>
                              <p className="truncate text-caption text-ink-tertiary">
                                {lead.email ?? lead.phone ?? 'No contact details'}
                              </p>
                            </div>
                          </div>
                        </TD>
                        <TD>
                          <StatusBadge status={lead.status} />
                        </TD>
                        <TD>
                          <PriorityBadge priority={lead.priority} />
                        </TD>
                        <TD>
                          <span className="text-small text-ink-secondary">
                            {ownersById.get(lead.owner_id ?? '')?.name ??
                              lead.owner_name ??
                              'Unassigned'}
                          </span>
                        </TD>
                        <TD>
                          <span className="text-small text-ink-secondary">
                            {formatDate(lead.last_activity_at)}
                          </span>
                        </TD>
                        <TD>
                          {lead.next_follow_up_at ? (
                            <span
                              className={cn(
                                'text-small',
                                overdue ? 'font-medium text-danger-600' : 'text-ink-secondary',
                              )}
                            >
                              {formatDateTime(lead.next_follow_up_at)}
                              {overdue ? ' · overdue' : ''}
                            </span>
                          ) : (
                            <span className="text-small text-ink-tertiary">None</span>
                          )}
                        </TD>
                        <TD>
                          <span className="text-small text-ink-secondary">
                            {formatDate(lead.created_at)}
                          </span>
                        </TD>
                        <TD>
                          <DropdownMenu
                            label={`Actions for ${lead.name}`}
                            items={rowActions(lead)}
                            trigger={
                              <span className="inline-flex size-8 items-center justify-center rounded-md text-ink-tertiary transition-colors hover:bg-surface-sunken hover:text-ink">
                                <MoreHorizontal className="size-4" strokeWidth={1.75} aria-hidden />
                              </span>
                            }
                          />
                        </TD>
                      </TR>
                    );
                  })}
                </TBody>
              </Table>
            </div>

            <ul className="divide-y divide-border md:hidden">
              {items.map((lead) => {
                const isSelected = selected.has(lead.id);
                const overdue =
                  lead.next_follow_up_at &&
                  new Date(lead.next_follow_up_at) < startOfDay();
                return (
                  <li key={lead.id} className="p-4">
                    <div className="flex items-start gap-3">
                      <Checkbox
                        aria-label={`Select ${lead.name}`}
                        checked={isSelected}
                        onChange={() => toggleOne(lead.id)}
                        label={<span className="sr-only">Select {lead.name}</span>}
                        className="mt-0.5"
                      />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <Link
                              to={`/app/leads/${lead.id}`}
                              className="block truncate text-body font-medium text-ink hover:text-accent-700"
                            >
                              {lead.name}
                            </Link>
                            <p className="truncate text-caption text-ink-tertiary">
                              {lead.email ?? lead.phone ?? 'No contact details'}
                            </p>
                          </div>
                          <DropdownMenu
                            label={`Actions for ${lead.name}`}
                            items={rowActions(lead)}
                            trigger={
                              <span className="inline-flex size-8 items-center justify-center rounded-md text-ink-tertiary hover:bg-surface-sunken hover:text-ink">
                                <MoreHorizontal className="size-4" strokeWidth={1.75} aria-hidden />
                              </span>
                            }
                          />
                        </div>
                        <div className="mt-2 flex flex-wrap items-center gap-1.5">
                          <StatusBadge status={lead.status} />
                          <PriorityBadge priority={lead.priority} />
                          <Badge tone="neutral">
                            {lead.course_interest ?? 'No course'}
                          </Badge>
                        </div>
                        <div className="mt-2 grid grid-cols-2 gap-1 text-caption text-ink-tertiary">
                          <span className="truncate">
                            Owner:{' '}
                            {ownersById.get(lead.owner_id ?? '')?.name ??
                              lead.owner_name ??
                              'Unassigned'}
                          </span>
                          <span className={overdue ? 'text-danger-600' : undefined}>
                            {lead.next_follow_up_at
                              ? `Due ${formatDateTime(lead.next_follow_up_at)}`
                              : 'No follow-up'}
                          </span>
                        </div>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>

            <div className="flex flex-col gap-3 border-t border-border px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-caption text-ink-tertiary tabular">
                Showing {first}–{last} of {total} {total === 1 ? 'lead' : 'leads'}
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

      <LeadFormDialog
        open={formOpen}
        onClose={() => {
          setFormOpen(false);
          setEditing(null);
        }}
        lead={editing}
        owners={owners.data ?? []}
        onSaved={() => {
          setFormOpen(false);
          setEditing(null);
          afterMutation();
        }}
      />

      <Dialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        title="Delete this lead?"
        description={
          deleting
            ? `${deleting.name} and their notes, follow-ups and activity will be removed. This cannot be undone.`
            : undefined
        }
        footer={
          <>
            <Button variant="ghost" onClick={() => setDeleting(null)} disabled={deletingBusy}>
              Cancel
            </Button>
            <Button variant="danger" onClick={() => void confirmDelete()} loading={deletingBusy}>
              Delete lead
            </Button>
          </>
        }
      >
        <p className="text-small text-ink-secondary">
          To keep the history but stop working the lead, archive it instead. Archived leads are
          excluded from the default list and metrics.
        </p>
      </Dialog>

      <Dialog
        open={Boolean(bulk)}
        onClose={() => setBulk(null)}
        title={
          bulk?.action === 'set_status'
            ? 'Set status for selected leads'
            : bulk?.action === 'set_priority'
              ? 'Set priority for selected leads'
              : 'Assign selected leads'
        }
        description={`${selected.size} ${selected.size === 1 ? 'lead' : 'leads'} selected. Invalid pipeline moves are skipped and reported.`}
        footer={
          <>
            <Button variant="ghost" onClick={() => setBulk(null)} disabled={bulkBusy}>
              Cancel
            </Button>
            <Button
              loading={bulkBusy}
              disabled={!bulkValue}
              onClick={async () => {
                if (!bulk || !bulkValue) return;
                setBulkBusy(true);
                await runBulk(bulk.action, bulkValue);
                setBulkBusy(false);
              }}
            >
              Apply to {selected.size}
            </Button>
          </>
        }
      >
        <Select
          label={
            bulk?.action === 'set_status'
              ? 'New status'
              : bulk?.action === 'set_priority'
                ? 'New priority'
                : 'New owner'
          }
          options={
            bulk?.action === 'set_status'
              ? LEAD_STATUS_OPTIONS
              : bulk?.action === 'set_priority'
                ? LEAD_PRIORITY_OPTIONS
                : (owners.data ?? []).map((item) => ({ value: item.id, label: item.name }))
          }
          placeholder="Choose a value"
          value={bulkValue}
          onChange={(event) => setBulkValue(event.target.value)}
        />
        {bulk?.action === 'set_status' ? (
          <p className="mt-2 text-caption text-ink-tertiary">
            For example, a new lead cannot move straight to converted. Those rows are skipped.
          </p>
        ) : null}
      </Dialog>

      <div className="flex items-center gap-1.5 text-caption text-ink-tertiary">
        <CheckCircle2 className="size-3.5 text-success-600" strokeWidth={1.75} aria-hidden />
        One pending follow-up per lead; completing one frees the slot.
      </div>
    </div>
  );
}
