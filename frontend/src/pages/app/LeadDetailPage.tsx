import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  Archive,
  ArrowLeft,
  CalendarClock,
  Check,
  Mail,
  MessageSquarePlus,
  MoreHorizontal,
  Pencil,
  Phone,
  Plus,
  RotateCcw,
  Sparkles,
  Trash2,
  UserRound,
} from 'lucide-react';
import { PageHeader } from '@/components/products/PageHeader';
import { QueryError } from '@/components/products/QueryError';
import { Notice } from '@/components/products/Notice';
import { LeadFormDialog } from '@/components/products/LeadFormDialog';
import { FollowUpDialog } from '@/components/products/FollowUpDialog';
import { ActivityTimeline } from '@/components/products/ActivityTimeline';
import { SuggestionCard, suggestionCopy } from '@/components/products/SuggestionCard';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Badge, PriorityBadge, StatusBadge } from '@/components/ui/Badge';
import { Select } from '@/components/ui/Select';
import { Textarea } from '@/components/ui/Textarea';
import { Dialog } from '@/components/ui/Dialog';
import { DropdownMenu } from '@/components/ui/DropdownMenu';
import { EmptyState } from '@/components/ui/EmptyState';
import { Skeleton, SkeletonText } from '@/components/ui/Skeleton';
import { useToast } from '@/components/ui/toast-context';
import { useAsync } from '@/hooks/useAsync';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { api, errorMessage } from '@/services';
import {
  AI_GENERATION_KINDS,
  AI_KIND_LABELS,
  CONTACT_METHOD_LABELS,
  LEAD_PRIORITY_OPTIONS,
  LEAD_SOURCE_LABELS,
  LEAD_STATUS_LABELS,
  LEAD_TRANSITIONS,
} from '@/config/domain';
import { copyText } from '@/utils/clipboard';
import type {
  AIGenerationKind,
  AISuggestion,
  FollowUp,
  LeadPriority,
  LeadStatus,
  Note,
} from '@/types/api';
import {
  formatDate,
  formatDateTime,
  formatRelative,
  initials,
} from '@/utils/format';

const followUpTone = {
  pending: 'warning',
  completed: 'success',
  cancelled: 'neutral',
} as const;

export function LeadDetailPage() {
  const { leadId = '' } = useParams<{ leadId: string }>();
  const navigate = useNavigate();
  const { toast } = useToast();

  const record = useAsync(async () => {
    const [lead, notes, followUps, activity, aiStatus, suggestions, owners] = await Promise.all([
      api.leads.get(leadId),
      api.notes.list(leadId),
      api.followUps.list({ lead_id: leadId, scope: 'all', page_size: 50 }),
      api.activity.list(leadId),
      api.ai.status(),
      api.ai.suggestions(leadId),
      api.meta.owners(),
    ]);
    return { lead, notes, followUps: followUps.items, activity, aiStatus, suggestions: suggestions.items, owners };
  }, [leadId]);

  const lead = record.data?.lead ?? null;
  useDocumentTitle(lead?.name ?? 'Lead details');

  const [noteBody, setNoteBody] = useState('');
  const [noteBusy, setNoteBusy] = useState(false);
  const [editingNote, setEditingNote] = useState<Note | null>(null);
  const [editBody, setEditBody] = useState('');
  const [editBusy, setEditBusy] = useState(false);
  const [deletingNote, setDeletingNote] = useState<Note | null>(null);
  const [noteDeleteBusy, setNoteDeleteBusy] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [followUpOpen, setFollowUpOpen] = useState(false);
  const [cancelTarget, setCancelTarget] = useState<FollowUp | null>(null);
  const [cancelBusy, setCancelBusy] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [aiKind, setAiKind] = useState<AIGenerationKind>('summary');
  const [aiBusy, setAiBusy] = useState<string | null>(null);
  const [busyLead, setBusyLead] = useState(false);

  useEffect(() => {
    setNoteBody('');
    setEditingNote(null);
    setDeletingNote(null);
    setEditOpen(false);
    setFollowUpOpen(false);
    setDeleteOpen(false);
  }, [leadId]);

  if (record.error) {
    return (
      <div className="space-y-4">
        <Link
          to="/app/leads"
          className="inline-flex items-center gap-1.5 text-small text-ink-tertiary hover:text-ink"
        >
          <ArrowLeft className="size-3.5" strokeWidth={1.75} aria-hidden />
          Back to leads
        </Link>
        <Card>
          <QueryError
            error={record.error}
            onRetry={record.refresh}
            title="Could not load this lead"
          />
        </Card>
      </div>
    );
  }

  if (!record.data || !lead) {
    return <LeadDetailSkeleton />;
  }

  const { notes, followUps, activity, aiStatus, suggestions, owners } = record.data;
  const ownersById = new Map(owners.map((owner) => [owner.id, owner]));
  const pendingFollowUp = followUps.find((item) => item.status === 'pending') ?? null;
  const history = followUps
    .filter((item) => item.status !== 'pending')
    .sort((a, b) => b.due_at.localeCompare(a.due_at))
    .slice(0, 5);
  const readySuggestions = suggestions.filter((item) => item.status === 'ready');

  const refresh = () => record.refresh();

  const updateLead = async (input: Parameters<typeof api.leads.update>[1]) => {
    setBusyLead(true);
    try {
      await api.leads.update(lead.id, input);
      toast({ tone: 'success', title: 'Lead updated' });
      refresh();
    } catch (error) {
      toast({ tone: 'error', title: 'Could not update lead', description: errorMessage(error) });
    } finally {
      setBusyLead(false);
    }
  };

  const addNote = async (event: FormEvent) => {
    event.preventDefault();
    if (!noteBody.trim()) return;
    setNoteBusy(true);
    try {
      await api.notes.create(lead.id, noteBody);
      setNoteBody('');
      toast({ tone: 'success', title: 'Note added' });
      refresh();
    } catch (error) {
      toast({ tone: 'error', title: 'Could not add note', description: errorMessage(error) });
    } finally {
      setNoteBusy(false);
    }
  };

  const saveNote = async () => {
    if (!editingNote) return;
    if (!editBody.trim()) return;
    setEditBusy(true);
    try {
      await api.notes.update(editingNote.id, editBody);
      setEditingNote(null);
      toast({ tone: 'success', title: 'Note updated' });
      refresh();
    } catch (error) {
      toast({ tone: 'error', title: 'Could not update note', description: errorMessage(error) });
    } finally {
      setEditBusy(false);
    }
  };

  const removeNote = async () => {
    if (!deletingNote) return;
    setNoteDeleteBusy(true);
    try {
      await api.notes.remove(deletingNote.id);
      setDeletingNote(null);
      toast({ tone: 'success', title: 'Note deleted' });
      refresh();
    } catch (error) {
      toast({ tone: 'error', title: 'Could not delete note', description: errorMessage(error) });
    } finally {
      setNoteDeleteBusy(false);
    }
  };

  const completeFollowUp = async (followUp: FollowUp) => {
    setAiBusy(followUp.id);
    try {
      await api.followUps.complete(followUp.id);
      toast({ tone: 'success', title: 'Follow-up completed', description: followUp.lead_name ?? undefined });
      refresh();
    } catch (error) {
      toast({ tone: 'error', title: 'Could not complete follow-up', description: errorMessage(error) });
    } finally {
      setAiBusy(null);
    }
  };

  const cancelFollowUp = async () => {
    if (!cancelTarget) return;
    setCancelBusy(true);
    try {
      await api.followUps.cancel(cancelTarget.id);
      setCancelTarget(null);
      toast({ tone: 'success', title: 'Follow-up cancelled' });
      refresh();
    } catch (error) {
      toast({ tone: 'error', title: 'Could not cancel follow-up', description: errorMessage(error) });
    } finally {
      setCancelBusy(false);
    }
  };

  const removeLead = async () => {
    setDeleteBusy(true);
    try {
      await api.leads.remove(lead.id);
      toast({ tone: 'success', title: 'Lead deleted', description: lead.name });
      navigate('/app/leads', { replace: true });
    } catch (error) {
      toast({ tone: 'error', title: 'Could not delete lead', description: errorMessage(error) });
      setDeleteBusy(false);
    }
  };

  const copySuggestion = async (suggestion: AISuggestion) => {
    if (await copyText(suggestionCopy(suggestion))) {
      toast({ tone: 'success', title: 'Copied to clipboard' });
    } else {
      toast({
        tone: 'error',
        title: 'Could not copy',
        description: 'Your browser blocked clipboard access.',
      });
    }
  };

  const applySuggestion = async (suggestion: AISuggestion) => {
    setAiBusy(suggestion.id);
    try {
      const result = await api.ai.apply(suggestion.id);
      toast({
        tone: 'success',
        title: 'Suggestion applied',
        description: result.lead ? `Updated ${result.lead.name}.` : undefined,
      });
      refresh();
    } catch (error) {
      toast({ tone: 'error', title: 'Could not apply suggestion', description: errorMessage(error) });
    } finally {
      setAiBusy(null);
    }
  };

  const dismissSuggestion = async (suggestion: AISuggestion) => {
    setAiBusy(suggestion.id);
    try {
      await api.ai.dismiss(suggestion.id);
      toast({ tone: 'success', title: 'Suggestion dismissed' });
      refresh();
    } catch (error) {
      toast({ tone: 'error', title: 'Could not dismiss suggestion', description: errorMessage(error) });
    } finally {
      setAiBusy(null);
    }
  };

  const generateSuggestion = async () => {
    setAiBusy('generate');
    try {
      await api.ai.generate(lead.id, aiKind);
      toast({ tone: 'success', title: 'Suggestion generated' });
      refresh();
    } catch (error) {
      toast({ tone: 'error', title: 'Generation failed', description: errorMessage(error) });
    } finally {
      setAiBusy(null);
    }
  };

  const statusOptions = [
    { value: lead.status, label: `${LEAD_STATUS_LABELS[lead.status]} (current)` },
    ...LEAD_TRANSITIONS[lead.status].map((status) => ({
      value: status,
      label: LEAD_STATUS_LABELS[status],
    })),
  ];

  return (
    <div className="space-y-4">
      <Link
        to="/app/leads"
        className="inline-flex items-center gap-1.5 text-small text-ink-tertiary hover:text-ink"
      >
        <ArrowLeft className="size-3.5" strokeWidth={1.75} aria-hidden />
        Back to leads
      </Link>

      <PageHeader
        title={lead.name}
        description={
          <span className="inline-flex flex-wrap items-center gap-x-2 gap-y-1">
            <StatusBadge status={lead.status} />
            <PriorityBadge priority={lead.priority} />
            <span>
              {lead.course_interest ?? 'No course selected'} ·{' '}
              {LEAD_SOURCE_LABELS[lead.source]} · created {formatDate(lead.created_at)}
            </span>
          </span>
        }
        actions={
          <>
            <Button variant="secondary" size="sm" onClick={() => setEditOpen(true)}>
              <Pencil className="size-3.5" strokeWidth={1.75} aria-hidden />
              Edit
            </Button>
            {lead.status !== 'archived' ? (
              <Button
                size="sm"
                onClick={() => setFollowUpOpen(true)}
                disabled={busyLead}
              >
                <CalendarClock className="size-3.5" strokeWidth={1.75} aria-hidden />
                {pendingFollowUp ? 'Reschedule' : 'Schedule follow-up'}
              </Button>
            ) : null}
            <DropdownMenu
              label={`More actions for ${lead.name}`}
              items={[
                {
                  label: lead.status === 'archived' ? 'Restore lead' : 'Archive lead',
                  icon: lead.status === 'archived' ? <RotateCcw /> : <Archive />,
                  onSelect: () =>
                    void updateLead({
                      status: lead.status === 'archived' ? 'new' : 'archived',
                    }),
                },
                { type: 'separator' },
                {
                  label: 'Delete lead',
                  icon: <Trash2 />,
                  destructive: true,
                  onSelect: () => setDeleteOpen(true),
                },
              ]}
              trigger={
                <span className="inline-flex size-8 items-center justify-center rounded-md border border-border-strong bg-surface text-ink-secondary shadow-xs hover:bg-surface-subtle">
                  <MoreHorizontal className="size-4" strokeWidth={1.75} aria-hidden />
                </span>
              }
            />
          </>
        }
      />

      {lead.status === 'archived' ? (
        <Notice tone="warning" title="This lead is archived">
          Archived leads are excluded from the default list and from metrics. Restore it before
          scheduling new follow-ups.
        </Notice>
      ) : null}

      <div className="grid gap-4 xl:grid-cols-[1.5fr_0.8fr]">
        <div className="space-y-4">
          <Card>
            <CardHeader title="Contact and enquiry" description={`Every detail captured with the enquiry.`} />
            <CardBody className="grid gap-5 sm:grid-cols-2">
              <dl className="space-y-3">
                <div>
                  <dt className="text-caption text-ink-tertiary">Email</dt>
                  <dd className="mt-0.5 text-small text-ink">
                    {lead.email ? (
                      <a href={`mailto:${lead.email}`} className="inline-flex items-center gap-1.5 hover:text-accent-700">
                        <Mail className="size-3.5 text-ink-tertiary" strokeWidth={1.75} aria-hidden />
                        {lead.email}
                      </a>
                    ) : (
                      <span className="text-ink-tertiary">Not provided</span>
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="text-caption text-ink-tertiary">Phone</dt>
                  <dd className="mt-0.5 text-small text-ink">
                    {lead.phone ? (
                      <a href={`tel:${lead.phone}`} className="inline-flex items-center gap-1.5 hover:text-accent-700">
                        <Phone className="size-3.5 text-ink-tertiary" strokeWidth={1.75} aria-hidden />
                        {lead.phone}
                      </a>
                    ) : (
                      <span className="text-ink-tertiary">Not provided</span>
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="text-caption text-ink-tertiary">Course interest</dt>
                  <dd className="mt-0.5 text-small text-ink">{lead.course_interest ?? 'Not specified'}</dd>
                </div>
                <div>
                  <dt className="text-caption text-ink-tertiary">Preferred contact</dt>
                  <dd className="mt-0.5 text-small text-ink">
                    {lead.preferred_contact_method
                      ? CONTACT_METHOD_LABELS[lead.preferred_contact_method]
                      : 'No preference'}
                  </dd>
                </div>
              </dl>

              <dl className="space-y-3">
                <div>
                  <dt className="text-caption text-ink-tertiary">Owner</dt>
                  <dd className="mt-0.5 text-small text-ink">{lead.owner_name ?? 'Unassigned'}</dd>
                </div>
                <div>
                  <dt className="text-caption text-ink-tertiary">Enquiries on record</dt>
                  <dd className="mt-0.5 text-small text-ink">{lead.enquiry_count}</dd>
                </div>
                <div>
                  <dt className="text-caption text-ink-tertiary">Last contacted</dt>
                  <dd className="mt-0.5 text-small text-ink">
                    {lead.last_contacted_at ? formatDateTime(lead.last_contacted_at) : 'Never'}
                  </dd>
                </div>
                <div>
                  <dt className="text-caption text-ink-tertiary">Last activity</dt>
                  <dd className="mt-0.5 text-small text-ink">{formatRelative(lead.last_activity_at)}</dd>
                </div>
              </dl>

              <div className="rounded-md border border-border bg-surface-subtle px-3 py-2.5 sm:col-span-2">
                <p className="text-caption text-ink-tertiary">Message from the enquiry</p>
                <p className="mt-1 text-small whitespace-pre-wrap text-ink">
                  {lead.message ?? 'No message was included with this enquiry.'}
                </p>
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardHeader
              title="Notes"
              description="Internal notes are visible to the team, never to the lead."
              actions={<Badge tone="neutral">{notes.length}</Badge>}
            />
            <CardBody className="space-y-4">
              <form onSubmit={addNote} className="space-y-2">
                <Textarea
                  label="Add a note"
                  rows={3}
                  maxLength={2000}
                  placeholder="What did the parent say? What should happen next?"
                  value={noteBody}
                  onChange={(event) => setNoteBody(event.target.value)}
                />
                <div className="flex items-center justify-between gap-3">
                  <span className="text-caption text-ink-tertiary tabular">
                    {noteBody.length}/2000
                  </span>
                  <Button
                    type="submit"
                    size="sm"
                    loading={noteBusy}
                    disabled={!noteBody.trim()}
                  >
                    <MessageSquarePlus className="size-3.5" strokeWidth={1.75} aria-hidden />
                    Add note
                  </Button>
                </div>
              </form>

              {notes.length === 0 ? (
                <EmptyState
                  icon={<MessageSquarePlus />}
                  title="No notes yet"
                  description="Write down what was discussed so the next call starts with context."
                  className="py-6"
                />
              ) : (
                <ul className="space-y-3">
                  {notes.map((note) => (
                    <li key={note.id} className="rounded-md border border-border bg-surface-subtle p-3">
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex min-w-0 items-center gap-2">
                          <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-surface text-[10px] font-medium text-ink-secondary">
                            {initials(note.author_name)}
                          </span>
                          <p className="truncate text-caption text-ink-tertiary">
                            <span className="font-medium text-ink-secondary">{note.author_name}</span> ·{' '}
                            <time dateTime={note.created_at} title={formatDateTime(note.created_at)}>
                              {formatRelative(note.created_at)}
                            </time>
                            {note.updated_at !== note.created_at ? ' · edited' : ''}
                          </p>
                        </div>
                        <DropdownMenu
                          label={`Actions for note from ${note.author_name}`}
                          items={[
                            {
                              label: 'Edit note',
                              icon: <Pencil />,
                              onSelect: () => {
                                setEditingNote(note);
                                setEditBody(note.body);
                              },
                            },
                            {
                              label: 'Delete note',
                              icon: <Trash2 />,
                              destructive: true,
                              onSelect: () => setDeletingNote(note),
                            },
                          ]}
                          trigger={
                            <span className="inline-flex size-7 items-center justify-center rounded-md text-ink-tertiary hover:bg-surface-sunken hover:text-ink">
                              <MoreHorizontal className="size-3.5" strokeWidth={1.75} aria-hidden />
                            </span>
                          }
                        />
                      </div>
                      <p className="mt-2 text-small whitespace-pre-wrap text-ink">{note.body}</p>
                    </li>
                  ))}
                </ul>
              )}
            </CardBody>
          </Card>

          <Card>
            <CardHeader
              title="Activity"
              description="Status changes, notes, follow-ups and automation attempts in one trail."
            />
            <CardBody>
              <ActivityTimeline
                activities={activity}
                emptyLabel="No activity recorded for this lead yet."
              />
            </CardBody>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader title="Pipeline" description="Changes save immediately." />
            <CardBody className="space-y-3">
              <Select
                label="Status"
                options={statusOptions}
                value={lead.status}
                disabled={busyLead}
                onChange={(event) => void updateLead({ status: event.target.value as LeadStatus })}
              />
              <Select
                label="Priority"
                options={LEAD_PRIORITY_OPTIONS}
                value={lead.priority}
                disabled={busyLead}
                onChange={(event) =>
                  void updateLead({ priority: event.target.value as LeadPriority })
                }
              />
              <Select
                label="Owner"
                options={owners.map((owner) => ({ value: owner.id, label: owner.name }))}
                value={lead.owner_id ?? ''}
                disabled={busyLead}
                onChange={(event) => void updateLead({ owner_id: event.target.value })}
              />
              <div className="border-t border-border pt-3">
                <dl className="space-y-2 text-small">
                  <div className="flex justify-between gap-2">
                    <dt className="text-ink-tertiary">Converted</dt>
                    <dd className="text-ink">
                      {lead.converted_at ? formatDate(lead.converted_at) : 'Not yet'}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-ink-tertiary">Owner</dt>
                    <dd className="inline-flex items-center gap-1 text-ink">
                      <UserRound className="size-3.5 text-ink-tertiary" strokeWidth={1.75} aria-hidden />
                      {ownersById.get(lead.owner_id ?? '')?.name ??
                        lead.owner_name ??
                        'Unassigned'}
                    </dd>
                  </div>
                </dl>
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardHeader
              title="Follow-up"
              description="One pending follow-up can exist for a lead."
              actions={
                lead.status !== 'archived' ? (
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => setFollowUpOpen(true)}
                  >
                    <Plus className="size-3.5" strokeWidth={1.75} aria-hidden />
                    {pendingFollowUp ? 'Reschedule' : 'Schedule'}
                  </Button>
                ) : null
              }
            />
            <CardBody className="space-y-3">
              {pendingFollowUp ? (
                <div className="rounded-md border border-warning-100 bg-warning-50 p-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-caption font-medium text-warning-700">Pending</p>
                      <p className="mt-0.5 text-small font-medium text-ink">
                        {formatDateTime(pendingFollowUp.due_at)}
                      </p>
                      <p className="text-caption text-ink-tertiary">
                        Assigned to {pendingFollowUp.assigned_to_name}
                      </p>
                    </div>
                    {pendingFollowUp.is_overdue ? (
                      <Badge tone="danger" dot>
                        Overdue
                      </Badge>
                    ) : null}
                  </div>
                  {pendingFollowUp.notes ? (
                    <p className="mt-2 text-small text-ink-secondary">{pendingFollowUp.notes}</p>
                  ) : null}
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    <Button
                      size="sm"
                      loading={aiBusy === pendingFollowUp.id}
                      onClick={() => void completeFollowUp(pendingFollowUp)}
                    >
                      <Check className="size-3.5" strokeWidth={2} aria-hidden />
                      Complete
                    </Button>
                    <Button variant="secondary" size="sm" onClick={() => setFollowUpOpen(true)}>
                      Reschedule
                    </Button>
                    <Button variant="ghost" size="sm" onClick={() => setCancelTarget(pendingFollowUp)}>
                      Cancel
                    </Button>
                  </div>
                </div>
              ) : (
                <div className="rounded-md border border-dashed border-border px-3 py-4 text-center">
                  <p className="text-small text-ink-secondary">No follow-up scheduled</p>
                  <p className="mt-0.5 text-caption text-ink-tertiary">
                    {lead.status === 'archived'
                      ? 'Restore this lead to schedule a follow-up.'
                      : 'Set a time so this lead does not go quiet.'}
                  </p>
                </div>
              )}

              {history.length > 0 ? (
                <div>
                  <p className="text-caption font-medium text-ink-tertiary uppercase tracking-[0.08em]">
                    Recent history
                  </p>
                  <ul className="mt-2 space-y-2">
                    {history.map((item) => (
                      <li key={item.id} className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="text-small text-ink">{formatDate(item.due_at)}</p>
                          <p className="text-caption text-ink-tertiary">
                            {item.completed_at
                              ? `Completed ${formatRelative(item.completed_at)}`
                              : 'Cancelled'}
                          </p>
                        </div>
                        <Badge tone={followUpTone[item.status]}>{item.status}</Badge>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
              <Link
                to="/app/follow-ups"
                className="inline-flex items-center gap-1 text-caption font-medium text-accent-600 hover:text-accent-700"
              >
                Open follow-up centre
              </Link>
            </CardBody>
          </Card>

          <Card>
            <CardHeader
              title="AI suggestions"
              description="Review-first. Nothing is applied automatically."
              actions={<Sparkles className="size-4 text-accent-600" strokeWidth={1.75} aria-hidden />}
            />
            <CardBody className="space-y-3">
              <Notice tone={aiStatus.enabled ? 'info' : 'warning'} title={aiStatus.enabled ? 'AI is enabled' : 'AI is not configured'}>
                {aiStatus.reason}
              </Notice>

              <div className="flex items-end gap-2">
                <Select
                  label="Generate"
                  options={AI_GENERATION_KINDS.map((kind) => ({
                    value: kind,
                    label: AI_KIND_LABELS[kind],
                  }))}
                  value={aiKind}
                  onChange={(event) => setAiKind(event.target.value as AIGenerationKind)}
                  disabled={!aiStatus.enabled}
                  className="flex-1"
                />
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void generateSuggestion()}
                  disabled={!aiStatus.enabled || aiBusy === 'generate'}
                  loading={aiBusy === 'generate'}
                  title={
                    aiStatus.enabled
                      ? 'Generate a suggestion'
                      : 'Generation is disabled until a provider is configured.'
                  }
                >
                  Generate
                </Button>
              </div>

              {readySuggestions.length === 0 ? (
                <div className="rounded-md border border-dashed border-border px-3 py-4 text-center">
                  <p className="text-small text-ink-secondary">No stored suggestions</p>
                  <p className="mt-0.5 text-caption text-ink-tertiary">
                    Nothing can be generated while no AI provider is configured in this build.
                  </p>
                </div>
              ) : (
                <div className="space-y-3">
                  {readySuggestions.map((suggestion) => (
                    <SuggestionCard
                      key={suggestion.id}
                      suggestion={suggestion}
                      showLead={false}
                      busy={aiBusy === suggestion.id}
                      onCopy={(item) => void copySuggestion(item)}
                      onApply={(item) => void applySuggestion(item)}
                      onDismiss={(item) => void dismissSuggestion(item)}
                    />
                  ))}
                </div>
              )}
              <p className="text-caption text-ink-tertiary">
                Suggestions are stored records for review. Nothing is sent or written to the lead
                automatically.
              </p>
            </CardBody>
          </Card>
        </div>
      </div>

      <LeadFormDialog
        open={editOpen}
        onClose={() => setEditOpen(false)}
        lead={lead}
        owners={owners}
        onSaved={() => {
          setEditOpen(false);
          refresh();
        }}
      />

      <FollowUpDialog
        open={followUpOpen}
        onClose={() => setFollowUpOpen(false)}
        lead={lead}
        existing={pendingFollowUp}
        owners={owners}
        onSaved={refresh}
      />

      <Dialog
        open={Boolean(editingNote)}
        onClose={() => setEditingNote(null)}
        title="Edit note"
        footer={
          <>
            <Button variant="ghost" onClick={() => setEditingNote(null)} disabled={editBusy}>
              Cancel
            </Button>
            <Button onClick={() => void saveNote()} loading={editBusy} disabled={!editBody.trim()}>
              Save note
            </Button>
          </>
        }
      >
        <Textarea
          label="Note"
          rows={5}
          maxLength={2000}
          value={editBody}
          onChange={(event) => setEditBody(event.target.value)}
        />
      </Dialog>

      <Dialog
        open={Boolean(deletingNote)}
        onClose={() => setDeletingNote(null)}
        title="Delete this note?"
        description="The note text will be removed. The activity trail keeps a record that a note was deleted."
        footer={
          <>
            <Button variant="ghost" onClick={() => setDeletingNote(null)} disabled={noteDeleteBusy}>
              Cancel
            </Button>
            <Button variant="danger" onClick={() => void removeNote()} loading={noteDeleteBusy}>
              Delete note
            </Button>
          </>
        }
      >
        <p className="text-small text-ink-secondary">{deletingNote?.body}</p>
      </Dialog>

      <Dialog
        open={Boolean(cancelTarget)}
        onClose={() => setCancelTarget(null)}
        title="Cancel this follow-up?"
        description={cancelTarget ? `Due ${formatDateTime(cancelTarget.due_at)}.` : undefined}
        footer={
          <>
            <Button variant="ghost" onClick={() => setCancelTarget(null)} disabled={cancelBusy}>
              Keep it
            </Button>
            <Button variant="danger" onClick={() => void cancelFollowUp()} loading={cancelBusy}>
              Cancel follow-up
            </Button>
          </>
        }
      >
        <p className="text-small text-ink-secondary">
          Cancelling removes it from the pending list. You can schedule a new follow-up afterwards.
        </p>
      </Dialog>

      <Dialog
        open={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        title="Delete this lead?"
        description={`${lead.name} and all notes, follow-ups and activity will be removed. This cannot be undone.`}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDeleteOpen(false)} disabled={deleteBusy}>
              Cancel
            </Button>
            <Button variant="danger" onClick={() => void removeLead()} loading={deleteBusy}>
              Delete lead
            </Button>
          </>
        }
      >
        <p className="text-small text-ink-secondary">
          Archiving keeps the record and removes the lead from active metrics. Delete only when the
          enquiry should not exist at all.
        </p>
      </Dialog>
    </div>
  );
}

function LeadDetailSkeleton() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Loading lead">
      <Skeleton className="h-3.5 w-24" />
      <div className="flex items-start justify-between gap-4">
        <div className="space-y-2">
          <Skeleton className="h-8 w-64" />
          <Skeleton className="h-4 w-80" />
        </div>
        <Skeleton className="h-8 w-40" />
      </div>
      <div className="grid gap-4 xl:grid-cols-[1.5fr_0.8fr]">
        <div className="space-y-4">
          <div className="rounded-lg border border-border bg-surface p-5">
            <Skeleton className="h-5 w-40" />
            <SkeletonText lines={5} className="mt-4" />
          </div>
          <div className="rounded-lg border border-border bg-surface p-5">
            <Skeleton className="h-5 w-24" />
            <SkeletonText lines={4} className="mt-4" />
          </div>
        </div>
        <div className="space-y-4">
          <div className="rounded-lg border border-border bg-surface p-5">
            <Skeleton className="h-5 w-28" />
            <SkeletonText lines={4} className="mt-4" />
          </div>
          <div className="rounded-lg border border-border bg-surface p-5">
            <Skeleton className="h-5 w-28" />
            <SkeletonText lines={3} className="mt-4" />
          </div>
        </div>
      </div>
    </div>
  );
}
