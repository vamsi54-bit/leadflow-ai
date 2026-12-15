import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { Input } from './Input';

describe('Input', () => {
  it('associates the label with the control', () => {
    render(<Input label="Full name" defaultValue="Ananya Rao" />);
    expect(screen.getByLabelText('Full name')).toHaveValue('Ananya Rao');
  });

  it('marks invalid controls and links the error message', () => {
    render(<Input label="Email" defaultValue="ananya@" error="Enter a complete email address." />);

    const input = screen.getByLabelText('Email');
    expect(input).toHaveAttribute('aria-invalid', 'true');

    const describedBy = input.getAttribute('aria-describedby');
    expect(describedBy).toBeTruthy();
    const message = document.getElementById(describedBy as string);
    expect(message).toHaveTextContent('Enter a complete email address.');
    expect(message).toHaveAttribute('role', 'alert');
  });

  it('shows hint text when there is no error, and hides it once an error exists', () => {
    const { rerender } = render(<Input label="Phone" hint="Include the country code." />);
    expect(screen.getByText('Include the country code.')).toBeInTheDocument();

    rerender(<Input label="Phone" hint="Include the country code." error="Phone is required." />);
    expect(screen.queryByText('Include the country code.')).not.toBeInTheDocument();
    expect(screen.getByText('Phone is required.')).toBeInTheDocument();
  });
});
