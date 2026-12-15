import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ToastProvider } from './Toast';
import { useToast } from './toast-context';

function Harness() {
  const { toast } = useToast();
  return (
    <>
      <button type="button" onClick={() => toast({ title: 'Saved', description: 'Changes recorded.' })}>
        Add success
      </button>
      <button type="button" onClick={() => toast({ tone: 'error', title: 'Could not save' })}>
        Add error
      </button>
    </>
  );
}

function renderToasts() {
  return render(
    <ToastProvider>
      <Harness />
    </ToastProvider>,
  );
}

describe('Toast', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('shows a toast and dismisses it after five seconds', () => {
    renderToasts();
    fireEvent.click(screen.getByRole('button', { name: 'Add success' }));

    expect(screen.getByText('Saved')).toBeInTheDocument();
    expect(screen.getByText('Changes recorded.')).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(5000);
    });

    expect(screen.queryByText('Saved')).not.toBeInTheDocument();
  });

  it('keeps errors until the user dismisses them', () => {
    renderToasts();
    fireEvent.click(screen.getByRole('button', { name: 'Add error' }));

    act(() => {
      vi.advanceTimersByTime(30000);
    });

    expect(screen.getByRole('alert')).toHaveTextContent('Could not save');

    fireEvent.click(screen.getByRole('button', { name: 'Dismiss notification' }));
    expect(screen.queryByText('Could not save')).not.toBeInTheDocument();
  });

  it('never stacks more than three toasts', () => {
    renderToasts();
    const button = screen.getByRole('button', { name: 'Add success' });
    fireEvent.click(button);
    fireEvent.click(button);
    fireEvent.click(button);
    fireEvent.click(button);

    expect(screen.getAllByText('Saved')).toHaveLength(3);
  });
});
