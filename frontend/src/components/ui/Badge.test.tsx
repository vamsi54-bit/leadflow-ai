import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { PriorityBadge, StatusBadge } from './Badge';

describe('StatusBadge', () => {
  it.each([
    ['new', 'New'],
    ['contacted', 'Contacted'],
    ['qualified', 'Qualified'],
    ['converted', 'Converted'],
    ['lost', 'Lost'],
    ['archived', 'Archived'],
  ] as const)('labels %s as "%s"', (status, label) => {
    render(<StatusBadge status={status} />);
    expect(screen.getByText(label)).toBeInTheDocument();
  });

  it('never relies on colour alone — every priority has a label', () => {
    render(
      <>
        <PriorityBadge priority="low" />
        <PriorityBadge priority="medium" />
        <PriorityBadge priority="high" />
        <PriorityBadge priority="urgent" />
      </>,
    );
    for (const label of ['Low', 'Medium', 'High', 'Urgent']) {
      expect(screen.getByText(label)).toBeInTheDocument();
    }
  });
});
