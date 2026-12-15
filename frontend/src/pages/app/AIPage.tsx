import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bot, RefreshCw, Sparkles } from 'lucide-react';
import { PageHeader } from '@/components/products/PageHeader';
import { Notice } from '@/components/products/Notice';
import { QueryError } from '@/components/products/QueryError';
import { SuggestionCard, suggestionCopy } from '@/components/products/SuggestionCard';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Select';
import { EmptyState } from '@/components/ui/EmptyState';
import { Skeleton } from '@/components/ui/Skeleton';
import { useToast } from '@/components/ui/toast-context';
import { useAsync } from '@/hooks/useAsync';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { api, errorMessage } from '@/services';
import { AI_GENERATION_KINDS, AI_KIND_LABELS, AI_STATUS_LABELS } from '@/config/domain';
import { copyText } from '@/utils/clipboard';
import type {
  AIGenerationKind,
  AISuggestion,
  AISuggestionKind,
  AISuggestionStatus,
  ReplyDraftTone,
} from '@/types/api';

export function AIPage() {
  useDocumentTitle('AI assistant');
  const { toast } = useToast();
  const [kind, setKind] = useState<AIGenerationKind>('summary');
  const [tone, setTone] = useState<ReplyDraftTone>('professional');
  const [leadId, setLeadId] = useState('');
  const [filterKind, setFilterKind] = useState('');
  const [filterStatus, setFilterStatus] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);

  const status = useAsync(() => api.ai.status(), []);
  const suggestions = useAsync(() => api.ai.suggestions(), []);
  const leads = useAsync(() => api.leads.list({ page_size: 100, sort: 'created_at:desc' }), []);

  const items = suggestions.data?.items ?? [];
  const filtered = useMemo(
    () =>
      items.filter((item) => {
        if (filterKind && item.kind !== filterKind) return false;
        if (filterStatus && item.status !== filterStatus) return false;
        return true;
      }),
    [items, filterKind, filterStatus],
  );

  const activeLeads = (leads.data?.items ?? []).filter((lead) => lead.status !== 'archived');
  const effectiveLeadId = leadId || activeLeads[0]?.id || '';

  const refreshAll = () => {
    status.refresh();
    suggestions.refresh();
  };

  const copy = async (suggestion: AISuggestion) => {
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

  const apply = async (suggestion: AISuggestion) => {
    setBusy(suggestion.id);
    try {
      const result = await api.ai.apply(suggestion.id);
      toast({
        tone: 'success',
        title: 'Suggestion applied',
        description: result.lead ? `Updated ${result.lead.name}.` : undefined,
      });
      refreshAll();
    } catch (error) {
      toast({ tone: 'error', title: 'Could not apply suggestion', description: errorMessage(error) });
    } finally {
      setBusy(null);
    }
  };

  const dismiss = async (suggestion: AISuggestion) => {
    setBusy(suggestion.id);
    try {
      await api.ai.dismiss(suggestion.id);
      toast({ tone: 'success', title: 'Suggestion dismissed' });
      refreshAll();
    } catch (error) {
      toast({ tone: 'error', title: 'Could not dismiss suggestion', description: errorMessage(error) });
    } finally {
      setBusy(null);
    }
  };

  const generate = async () => {
    if (!effectiveLeadId) return;
    setGenerating(true);
    try {
      await api.ai.generate(effectiveLeadId, kind, { tone });
      toast({ tone: 'success', title: 'Suggestion generated' });
      refreshAll();
    } catch (error) {
      toast({ tone: 'error', title: 'Generation failed', description: errorMessage(error) });
    } finally {
      setGenerating(false);
    }
  };

  const readyCount = items.filter((item) => item.status === 'ready').length;
  const appliedCount = items.filter((item) => item.status === 'applied').length;

  return (
    <div className="space-y-4">
      <PageHeader
        title="AI assistant"
        description="Summaries, insights, follow-up drafts and next steps — each reviewed by a person before use."
        actions={
          <Button variant="secondary" size="sm" onClick={refreshAll} loading={status.loading}>
            <RefreshCw className="size-3.5" strokeWidth={1.75} aria-hidden />
            Refresh status
          </Button>
        }
      />

      {status.error ? (
        <Card>
          <QueryError error={status.error} onRetry={status.refresh} title="Could not read AI status" />
        </Card>
      ) : status.data ? (
        <Notice
          tone={status.data.enabled ? 'info' : 'warning'}
          title={status.data.enabled ? 'AI generation is enabled' : 'AI is not configured'}
        >
          {status.data.reason}{' '}
          {status.data.enabled
            ? 'Each suggestion still needs a person to apply it.'
            : 'Generation is disabled in this build, so nothing new can be created here. Any stored suggestions are shown below and labelled.'}
        </Notice>
      ) : (
        <Skeleton className="h-16 w-full rounded-lg" />
      )}

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1.4fr_0.6fr]">
        <Card>
          <CardHeader
            className="flex-wrap"
            title="Suggestions"
            description={`${readyCount} ready for review · ${appliedCount} applied. Every suggestion is reference only; nothing is sent or changed automatically.`}
            actions={
              <div className="flex flex-wrap gap-2">
                <Select
                  aria-label="Filter by suggestion kind"
                  className="w-full sm:w-auto"
                  options={[
                    { value: '', label: 'All kinds' },
                    ...(Object.keys(AI_KIND_LABELS) as AISuggestionKind[]).map((value) => ({
                      value,
                      label: AI_KIND_LABELS[value],
                    })),
                  ]}
                  value={filterKind}
                  onChange={(event) => setFilterKind(event.target.value)}
                />
                <Select
                  aria-label="Filter by suggestion status"
                  className="w-full sm:w-auto"
                  options={[
                    { value: '', label: 'All statuses' },
                    ...(Object.keys(AI_STATUS_LABELS) as AISuggestionStatus[]).map((value) => ({
                      value,
                      label: AI_STATUS_LABELS[value],
                    })),
                  ]}
                  value={filterStatus}
                  onChange={(event) => setFilterStatus(event.target.value)}
                />
              </div>
            }
          />
          {suggestions.loading && !suggestions.data ? (
            <CardBody className="space-y-3">
              <Skeleton className="h-40 w-full rounded-lg" />
              <Skeleton className="h-40 w-full rounded-lg" />
            </CardBody>
          ) : suggestions.error ? (
            <QueryError error={suggestions.error} onRetry={suggestions.refresh} />
          ) : filtered.length === 0 ? (
            <EmptyState
              icon={<Sparkles />}
              title={items.length === 0 ? 'No suggestions yet' : 'No suggestions match'}
              description={
                items.length === 0
                  ? 'Configure an AI provider to generate suggestions. Until then, nothing is generated or applied automatically.'
                  : 'Change the kind or status filter to see stored suggestions.'
              }
            />
          ) : (
            <CardBody className="space-y-3">
              {filtered.map((suggestion) => (
                <SuggestionCard
                  key={suggestion.id}
                  suggestion={suggestion}
                  busy={busy === suggestion.id}
                  onCopy={(item) => void copy(item)}
                  onApply={(item) => void apply(item)}
                  onDismiss={(item) => void dismiss(item)}
                />
              ))}
            </CardBody>
          )}
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader
              title="Generate a suggestion"
              description="Pick a lead and a kind. Generation stays disabled until a provider is configured."
            />
            <CardBody className="space-y-3">
              <Select
                label="Lead"
                options={activeLeads.map((lead) => ({
                  value: lead.id,
                  label: `${lead.name}${lead.course_interest ? ` · ${lead.course_interest}` : ''}`,
                }))}
                value={effectiveLeadId}
                disabled={!status.data?.enabled || activeLeads.length === 0}
                onChange={(event) => setLeadId(event.target.value)}
              />
              <Select
                label="Kind"
                options={AI_GENERATION_KINDS.map((value) => ({
                  value,
                  label: AI_KIND_LABELS[value],
                }))}
                value={kind}
                onChange={(event) => setKind(event.target.value as AIGenerationKind)}
                disabled={!status.data?.enabled}
              />
              {kind === 'reply_draft' ? (
                <Select
                  label="Tone"
                  options={[
                    { value: 'professional', label: 'Professional' },
                    { value: 'friendly', label: 'Friendly' },
                    { value: 'concise', label: 'Concise' },
                  ]}
                  value={tone}
                  onChange={(event) => setTone(event.target.value as ReplyDraftTone)}
                  disabled={!status.data?.enabled}
                />
              ) : null}
              <Button
                className="w-full"
                onClick={() => void generate()}
                loading={generating}
                disabled={!status.data?.enabled || !effectiveLeadId}
                title={
                  status.data?.enabled
                    ? 'Generate this suggestion'
                    : 'AI generation is disabled until a provider is configured.'
                }
              >
                <Sparkles className="size-3.5" strokeWidth={1.75} aria-hidden />
                Generate
              </Button>
              <p className="text-caption text-ink-tertiary">
                Generating never changes a lead and never sends a message. Suggestions are stored for
                review; dismiss the ones you do not need.
              </p>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="What each kind does" />
            <CardBody>
              <dl className="space-y-3 text-small">
                <div>
                  <dt className="font-medium text-ink">Lead summary</dt>
                  <dd className="text-ink-tertiary">
                    Condenses the lead history into key points and a suggested next step. Reference
                    only.
                  </dd>
                </div>
                <div>
                  <dt className="font-medium text-ink">Lead insights</dt>
                  <dd className="text-ink-tertiary">
                    Surfaces factual observations, possible risks and where to focus next. Reference
                    only.
                  </dd>
                </div>
                <div>
                  <dt className="font-medium text-ink">Reply draft</dt>
                  <dd className="text-ink-tertiary">
                    Drafts a follow-up message for a counsellor to review and copy. Nothing is sent.
                  </dd>
                </div>
                <div>
                  <dt className="font-medium text-ink">Next step</dt>
                  <dd className="text-ink-tertiary">
                    Recommends one concrete next action, its rationale and urgency. Reference only.
                  </dd>
                </div>
              </dl>
            </CardBody>
          </Card>

          <Card>
            <CardBody className="flex items-start gap-3">
              <span className="flex size-8 shrink-0 items-center justify-center rounded-full border border-accent-100 bg-accent-50 text-accent-600">
                <Bot className="size-4" strokeWidth={1.75} aria-hidden />
              </span>
              <div>
                <p className="text-small font-medium text-ink">No automatic sending</p>
                <p className="mt-1 text-caption text-ink-tertiary">
                  LeadFlow AI will not email a lead, change a status or book a follow-up without a
                  person choosing it. The AI panel in each lead states the same limit.
                </p>
                <Link
                  to="/app/leads"
                  className="mt-2 inline-flex items-center gap-1 text-caption font-medium text-accent-600 hover:text-accent-700"
                >
                  Browse leads
                </Link>
              </div>
            </CardBody>
          </Card>
        </div>
      </div>
    </div>
  );
}
