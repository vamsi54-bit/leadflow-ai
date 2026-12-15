import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import type { AISuggestion, AISuggestionKind } from '@/types/api';
import { SuggestionCard, suggestionCopy } from './SuggestionCard';

function suggestion(
  kind: AISuggestionKind,
  content: Record<string, unknown>,
): AISuggestion {
  return {
    id: `suggestion-${kind}`,
    lead_id: 'lead-1',
    lead_name: 'Asha Verma',
    kind,
    status: 'ready',
    provider: 'gemini',
    model: 'gemini-test',
    content,
    latency_ms: 42,
    cached: false,
    disclaimer: 'AI-generated suggestion. Review before acting.',
    created_at: new Date().toISOString(),
  };
}

function renderCard(item: AISuggestion) {
  return render(
    <MemoryRouter>
      <SuggestionCard suggestion={item} onCopy={vi.fn()} onApply={vi.fn()} onDismiss={vi.fn()} />
    </MemoryRouter>,
  );
}

describe('SuggestionCard', () => {
  it('renders insights as text, never as HTML', () => {
    renderCard(
      suggestion('insights', {
        headline: 'Warm JEE enquiry',
        observations: ['Asked about weekend batches', '<img src=x onerror=alert(1)>'],
        risks: [],
        recommended_focus: 'Confirm the timetable on a call.',
      }),
    );

    expect(screen.getByText('Warm JEE enquiry')).toBeInTheDocument();
    expect(screen.getByText('Asked about weekend batches')).toBeInTheDocument();
    expect(screen.getByText('<img src=x onerror=alert(1)>')).toBeInTheDocument();
    expect(document.querySelector('img')).toBeNull();
  });

  it('renders a next step with its urgency', () => {
    renderCard(
      suggestion('next_step', {
        next_step: 'Call to confirm the weekend batch',
        rationale: 'The lead asked for a callback.',
        urgency: 'high',
      }),
    );

    expect(screen.getByText('Call to confirm the weekend batch')).toBeInTheDocument();
    expect(screen.getByText('Urgency: high')).toBeInTheDocument();
  });

  it('keeps generated capabilities reference only', () => {
    for (const kind of ['summary', 'insights', 'reply_draft', 'next_step'] as const) {
      const { unmount } = renderCard(suggestion(kind, { summary: 'x' }));
      expect(screen.getByRole('button', { name: 'Apply' })).toBeDisabled();
      unmount();
    }
  });

  it('still applies a stored legacy categorisation', () => {
    renderCard(
      suggestion('categorization', {
        course_category: 'JEE',
        priority: 'high',
        confidence: 0.8,
        rationale: 'The message mentions JEE.',
      }),
    );

    expect(screen.getByRole('button', { name: 'Apply' })).toBeEnabled();
  });

  it('copies every generated shape for review', () => {
    const insights = suggestionCopy(
      suggestion('insights', {
        headline: 'Warm enquiry',
        observations: ['Weekend batch'],
        risks: ['No callback yet'],
        recommended_focus: 'Call today.',
      }),
    );
    expect(insights).toContain('Warm enquiry');
    expect(insights).toContain('- Weekend batch');
    expect(insights).toContain('Focus: Call today.');

    const nextStep = suggestionCopy(
      suggestion('next_step', {
        next_step: 'Call today',
        rationale: 'The lead asked for a callback.',
        urgency: 'medium',
      }),
    );
    expect(nextStep).toContain('Next step: Call today');
    expect(nextStep).toContain('Urgency: medium');
  });
});
