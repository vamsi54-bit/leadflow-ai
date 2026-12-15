import {
  ArrowRight,
  Check,
  Copy,
  FileText,
  Flag,
  Lightbulb,
  Mail,
  Sparkles,
  Tags,
  X,
} from 'lucide-react';
import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { AI_KIND_LABELS, AI_STATUS_LABELS } from '@/config/domain';
import type { AISuggestion, AISuggestionKind } from '@/types/api';
import { formatRelative, formatPercent } from '@/utils/format';

const kindIcon: Record<AISuggestionKind, ReactNode> = {
  summary: <FileText className="size-3.5" strokeWidth={1.75} aria-hidden />,
  insights: <Lightbulb className="size-3.5" strokeWidth={1.75} aria-hidden />,
  reply_draft: <Mail className="size-3.5" strokeWidth={1.75} aria-hidden />,
  next_step: <ArrowRight className="size-3.5" strokeWidth={1.75} aria-hidden />,
  categorization: <Tags className="size-3.5" strokeWidth={1.75} aria-hidden />,
  priority: <Flag className="size-3.5" strokeWidth={1.75} aria-hidden />,
};

const statusTone = {
  ready: 'accent',
  applied: 'success',
  dismissed: 'neutral',
  failed: 'danger',
} as const;

function text(value: unknown): string {
  return typeof value === 'string' ? value : '';
}

function list(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string') : [];
}

function confidence(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

export function suggestionCopy(suggestion: AISuggestion): string {
  const content = suggestion.content;
  switch (suggestion.kind) {
    case 'summary':
      return [
        text(content.summary),
        '',
        ...list(content.key_points).map((point) => `- ${point}`),
        '',
        `Next step: ${text(content.next_step)}`,
      ].join('\n');
    case 'reply_draft':
      return `Subject: ${text(content.subject)}\n\n${text(content.body)}`;
    case 'insights':
      return [
        text(content.headline),
        '',
        ...list(content.observations).map((point) => `- ${point}`),
        ...(list(content.risks).length
          ? ['', 'Risks:', ...list(content.risks).map((risk) => `- ${risk}`)]
          : []),
        '',
        `Focus: ${text(content.recommended_focus)}`,
      ].join('\n');
    case 'next_step':
      return [
        `Next step: ${text(content.next_step)}`,
        '',
        text(content.rationale),
        '',
        `Urgency: ${text(content.urgency)}`,
      ].join('\n');
    case 'categorization':
      return [
        `Course: ${text(content.course_category)}`,
        `Priority: ${text(content.priority)}`,
        `Confidence: ${formatPercent(confidence(content.confidence) ? confidence(content.confidence)! * 100 : null)}`,
        text(content.rationale),
      ].join('\n');
    case 'priority':
      return [
        `Priority: ${text(content.priority)}`,
        `Confidence: ${formatPercent(confidence(content.confidence) ? confidence(content.confidence)! * 100 : null)}`,
        text(content.rationale),
      ].join('\n');
    default:
      return '';
  }
}

export function SuggestionCard({
  suggestion,
  onApply,
  onDismiss,
  onCopy,
  busy = false,
  showLead = true,
}: {
  suggestion: AISuggestion;
  onApply?: (suggestion: AISuggestion) => void;
  onDismiss?: (suggestion: AISuggestion) => void;
  onCopy: (suggestion: AISuggestion) => void;
  busy?: boolean;
  showLead?: boolean;
}) {
  const content = suggestion.content;
  const isActionable =
    suggestion.kind === 'categorization' || suggestion.kind === 'priority';
  const confidenceValue = confidence(content.confidence);

  return (
    <article className="rounded-lg border border-border bg-surface shadow-xs">
      <header className="flex flex-wrap items-start justify-between gap-2 border-b border-border px-4 py-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge tone="neutral">
              <span className="flex items-center gap-1">
                {kindIcon[suggestion.kind]}
                {AI_KIND_LABELS[suggestion.kind]}
              </span>
            </Badge>
            <Badge tone={statusTone[suggestion.status]}>
              {AI_STATUS_LABELS[suggestion.status]}
            </Badge>
            {suggestion.provider === 'demo-fixture' ? (
              <Badge tone="neutral">Stored sample</Badge>
            ) : suggestion.cached ? (
              <Badge tone="neutral">Cached result</Badge>
            ) : null}
          </div>
          {showLead ? (
            <p className="mt-1.5 text-small text-ink-secondary">
              <Link
                to={`/app/leads/${suggestion.lead_id}`}
                className="font-medium text-ink hover:text-accent-700"
              >
                {suggestion.lead_name}
              </Link>{' '}
              · {formatRelative(suggestion.created_at)}
            </p>
          ) : (
            <p className="mt-1.5 text-caption text-ink-tertiary">
              {formatRelative(suggestion.created_at)}
            </p>
          )}
        </div>
      </header>

      <div className="space-y-3 px-4 py-4">
        {suggestion.kind === 'summary' ? (
          <>
            <p className="text-small text-ink">{text(content.summary)}</p>
            {list(content.key_points).length > 0 ? (
              <ul className="space-y-1">
                {list(content.key_points).map((point) => (
                  <li key={point} className="flex items-start gap-1.5 text-small text-ink-secondary">
                    <span className="mt-2 size-1 shrink-0 rounded-full bg-ink-tertiary" aria-hidden />
                    {point}
                  </li>
                ))}
              </ul>
            ) : null}
            {text(content.next_step) ? (
              <p className="rounded-md border border-accent-100 bg-accent-50 px-3 py-2 text-small text-accent-700">
                <span className="font-medium">Suggested next step: </span>
                {text(content.next_step)}
              </p>
            ) : null}
          </>
        ) : null}

        {suggestion.kind === 'insights' ? (
          <div className="space-y-2">
            <p className="text-label font-medium text-ink">{text(content.headline)}</p>
            {list(content.observations).length > 0 ? (
              <ul className="space-y-1">
                {list(content.observations).map((point) => (
                  <li key={point} className="flex items-start gap-1.5 text-small text-ink-secondary">
                    <span className="mt-2 size-1 shrink-0 rounded-full bg-ink-tertiary" aria-hidden />
                    {point}
                  </li>
                ))}
              </ul>
            ) : null}
            {list(content.risks).length > 0 ? (
              <div className="rounded-md border border-warning-100 bg-warning-50 px-3 py-2">
                <p className="text-caption font-medium text-warning-700">Risks to check</p>
                <ul className="mt-1 space-y-1">
                  {list(content.risks).map((risk) => (
                    <li key={risk} className="text-small text-ink-secondary">
                      {risk}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            {text(content.recommended_focus) ? (
              <p className="rounded-md border border-accent-100 bg-accent-50 px-3 py-2 text-small text-accent-700">
                <span className="font-medium">Focus: </span>
                {text(content.recommended_focus)}
              </p>
            ) : null}
          </div>
        ) : null}

        {suggestion.kind === 'next_step' ? (
          <div className="space-y-2">
            <p className="text-label font-medium text-ink">{text(content.next_step)}</p>
            <p className="text-small text-ink-secondary">{text(content.rationale)}</p>
            {text(content.urgency) ? (
              <p className="text-caption text-ink-tertiary">
                Urgency: {text(content.urgency)}
              </p>
            ) : null}
          </div>
        ) : null}

        {suggestion.kind === 'reply_draft' ? (
          <div>
            <p className="text-label font-medium text-ink">{text(content.subject)}</p>
            <p className="mt-1.5 whitespace-pre-wrap text-small text-ink-secondary">
              {text(content.body)}
            </p>
            {text(content.tone) ? (
              <p className="mt-2 text-caption text-ink-tertiary">Tone: {text(content.tone)}</p>
            ) : null}
          </div>
        ) : null}

        {suggestion.kind === 'categorization' ? (
          <div className="grid gap-2 sm:grid-cols-2">
            <div className="rounded-md border border-border bg-surface-subtle px-3 py-2">
              <p className="text-caption text-ink-tertiary">Suggested course</p>
              <p className="text-small font-medium text-ink">{text(content.course_category) || '—'}</p>
            </div>
            <div className="rounded-md border border-border bg-surface-subtle px-3 py-2">
              <p className="text-caption text-ink-tertiary">Suggested priority</p>
              <p className="text-small font-medium text-ink">{text(content.priority) || '—'}</p>
            </div>
            <p className="text-caption text-ink-tertiary sm:col-span-2">
              {text(content.rationale)}
              {confidenceValue !== null ? ` · ${formatPercent(confidenceValue * 100)} confidence` : ''}
            </p>
          </div>
        ) : null}

        {suggestion.kind === 'priority' ? (
          <div>
            <p className="text-small text-ink">
              Suggested priority: <span className="font-medium">{text(content.priority) || '—'}</span>
              {confidenceValue !== null
                ? ` · ${formatPercent(confidenceValue * 100)} confidence`
                : ''}
            </p>
            <p className="mt-1 text-caption text-ink-tertiary">{text(content.rationale)}</p>
          </div>
        ) : null}

        <p className="flex items-start gap-1.5 text-caption text-ink-tertiary">
          <Sparkles className="mt-0.5 size-3 shrink-0" strokeWidth={1.75} aria-hidden />
          {suggestion.disclaimer}
        </p>
      </div>

      <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-border px-4 py-2.5">
        <p className="text-caption text-ink-tertiary">
          {suggestion.provider === 'demo-fixture'
            ? 'Stored demo suggestion — not generated live'
            : `${suggestion.provider ?? 'Stored suggestion'}${suggestion.model ? ` · ${suggestion.model}` : ''}`}
        </p>
        <div className="flex items-center gap-1.5">
          <Button variant="ghost" size="sm" onClick={() => onCopy(suggestion)}>
            <Copy className="size-3.5" strokeWidth={1.75} aria-hidden />
            Copy
          </Button>
          {suggestion.status === 'ready' && onDismiss ? (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => onDismiss(suggestion)}
              disabled={busy}
            >
              <X className="size-3.5" strokeWidth={1.75} aria-hidden />
              Dismiss
            </Button>
          ) : null}
          {suggestion.status === 'ready' && onApply ? (
            <Button
              size="sm"
              onClick={() => onApply(suggestion)}
              disabled={busy || !isActionable}
              title={
                isActionable
                  ? 'Apply this stored suggestion to the lead'
                  : 'Only stored categorisation and priority suggestions can be applied.'
              }
            >
              <Check className="size-3.5" strokeWidth={2} aria-hidden />
              Apply
            </Button>
          ) : null}
        </div>
      </footer>
    </article>
  );
}
