import { AlertCircle } from 'lucide-react';
import { useId, type ComponentProps, type ReactNode } from 'react';
import { cn } from '@/utils/cn';

export const controlClasses =
  'w-full rounded-md border bg-surface px-3 text-body text-ink shadow-xs ' +
  'placeholder:text-ink-tertiary transition-colors duration-[120ms] ' +
  'hover:border-border-strong disabled:cursor-not-allowed disabled:bg-surface-subtle disabled:text-ink-tertiary ' +
  'read-only:bg-surface-subtle';

export function FieldLabel({
  htmlFor,
  children,
  required,
  className,
}: {
  htmlFor: string;
  children: ReactNode;
  required?: boolean;
  className?: string;
}) {
  return (
    <label htmlFor={htmlFor} className={cn('block text-label font-medium text-ink', className)}>
      {children}
      {required ? <span className="ml-1 font-normal text-ink-tertiary">(required)</span> : null}
    </label>
  );
}

export function FieldMessage({
  id,
  error,
  hint,
}: {
  id: string;
  error?: string;
  hint?: string;
}) {
  if (error) {
    return (
      <p id={id} className="flex items-start gap-1 text-caption text-danger-600" role="alert">
        <AlertCircle className="mt-px size-3.5 shrink-0" strokeWidth={2} aria-hidden />
        <span>{error}</span>
      </p>
    );
  }
  if (hint) {
    return (
      <p id={id} className="text-caption text-ink-tertiary">
        {hint}
      </p>
    );
  }
  return null;
}

type FieldShellProps = {
  id: string;
  label?: string;
  hint?: string;
  error?: string;
  required?: boolean;
  className?: string;
  children: ReactNode;
};

export function FieldShell({
  id,
  label,
  hint,
  error,
  required,
  className,
  children,
}: FieldShellProps) {
  return (
    <div className={cn('space-y-1.5', className)}>
      {label ? (
        <FieldLabel htmlFor={id} required={required}>
          {label}
        </FieldLabel>
      ) : null}
      {children}
      <FieldMessage id={`${id}-message`} error={error} hint={hint} />
    </div>
  );
}

export type InputProps = Omit<ComponentProps<'input'>, 'id'> & {
  id?: string;
  label?: string;
  hint?: string;
  error?: string;
};

export function Input({ id, label, hint, error, required, className, ...props }: InputProps) {
  const generatedId = useId();
  const fieldId = id ?? generatedId;
  const describedBy = error || hint ? `${fieldId}-message` : undefined;

  return (
    <FieldShell id={fieldId} label={label} hint={hint} error={error} required={required}>
      <input
        id={fieldId}
        required={required}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        className={cn(
          controlClasses,
          'h-9',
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
