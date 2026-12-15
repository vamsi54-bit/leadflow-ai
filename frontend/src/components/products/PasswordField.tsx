import { Eye, EyeOff } from 'lucide-react';
import { useId, useState, type ComponentProps } from 'react';
import { FieldShell, controlClasses } from '@/components/ui/Input';
import { cn } from '@/utils/cn';

export function PasswordField({
  id,
  label,
  hint,
  error,
  className,
  ...props
}: Omit<ComponentProps<'input'>, 'id' | 'type'> & {
  id?: string;
  label?: string;
  hint?: string;
  error?: string;
}) {
  const generatedId = useId();
  const fieldId = id ?? generatedId;
  const [visible, setVisible] = useState(false);
  const describedBy = error || hint ? `${fieldId}-message` : undefined;

  return (
    <FieldShell id={fieldId} label={label} hint={hint} error={error} required={props.required}>
      <div className="relative">
        <input
          id={fieldId}
          type={visible ? 'text' : 'password'}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className={cn(
            controlClasses,
            'h-9 pr-10',
            error
              ? 'border-danger-600 focus:border-danger-600'
              : 'border-border-strong focus:border-accent-500',
            className,
          )}
          {...props}
        />
        <button
          type="button"
          onClick={() => setVisible((value) => !value)}
          aria-label={visible ? 'Hide password' : 'Show password'}
          aria-pressed={visible}
          className="absolute top-1/2 right-1.5 inline-flex size-7 -translate-y-1/2 items-center justify-center rounded-sm text-ink-tertiary transition-colors hover:bg-surface-sunken hover:text-ink"
        >
          {visible ? (
            <EyeOff className="size-3.5" strokeWidth={1.75} aria-hidden />
          ) : (
            <Eye className="size-3.5" strokeWidth={1.75} aria-hidden />
          )}
        </button>
      </div>
    </FieldShell>
  );
}
