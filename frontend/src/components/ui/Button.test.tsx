import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Button } from './Button';

describe('Button', () => {
  it('renders its label and forwards clicks', async () => {
    const onClick = vi.fn();
    render(<Button onClick={onClick}>Add lead</Button>);

    const button = screen.getByRole('button', { name: 'Add lead' });
    expect(button).toHaveAttribute('type', 'button');

    await userEvent.click(button);
    expect(onClick).toHaveBeenCalledOnce();
  });

  it('blocks interaction and announces busy while loading', async () => {
    const onClick = vi.fn();
    render(
      <Button loading onClick={onClick}>
        Save changes
      </Button>,
    );

    const button = screen.getByRole('button', { name: 'Save changes' });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute('aria-busy', 'true');

    await userEvent.click(button);
    expect(onClick).not.toHaveBeenCalled();
  });

  it('keeps icon-only buttons labelled', () => {
    render(
      <Button iconOnly aria-label="Search leads">
        <span aria-hidden>icon</span>
      </Button>,
    );

    expect(screen.getByRole('button', { name: 'Search leads' })).toBeInTheDocument();
  });
});
