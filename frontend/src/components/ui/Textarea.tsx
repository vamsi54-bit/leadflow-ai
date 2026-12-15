import { useId, type ComponentProps } from 'react';
import { cn } from '@/utils/cn';
import { FieldShell, controlClasses } from './Input';

export type TextareaProps = Omit<ComponentProps<'textarea'>, 'id'> & {
  id?: string;
  label?: string;
  hint?: string;
  error?: string;
};

export function Textarea({
  id,
  label,
  hint,
  error,
  required,
  className,
  rows = 4,
  ...props
}: TextareaProps) {
  const generatedId = useId();
  const fieldId = id ?? generatedId;
  const describedBy = error || hint ? `${fieldId}-message` : undefined;

  return (
    <FieldShell id={fieldId} label={label} hint={hint} error={error} required={required}>
      <textarea
        id={fieldId}
        rows={rows}
        required={required}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        className={cn(
          controlClasses,
          'min-h-22 resize-y py-2 leading-6',
          error
            ? 'border-danger-600 focus:border-danger-600'
            : 'border-border-strong focus:border-accent-500',
          className,
        )}
        {...props}
      />
    </FieldShell>
  );
}
