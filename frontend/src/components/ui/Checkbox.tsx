import { Check } from 'lucide-react';
import { useId, type ComponentProps, type ReactNode } from 'react';
import { cn } from '@/utils/cn';

export type CheckboxProps = Omit<ComponentProps<'input'>, 'type' | 'id'> & {
  id?: string;
  label: ReactNode;
  description?: string;
};

export function Checkbox({ id, label, description, className, ...props }: CheckboxProps) {
  const generatedId = useId();
  const fieldId = id ?? generatedId;
  const descriptionId = description ? `${fieldId}-description` : undefined;

  return (
    <label
      htmlFor={fieldId}
      className={cn(
        'group flex cursor-pointer items-start gap-2.5',
        props.disabled && 'cursor-not-allowed opacity-60',
        className,
      )}
    >
      <span className="relative mt-0.5 inline-flex size-4 shrink-0">
        <input
          id={fieldId}
          type="checkbox"
          aria-describedby={descriptionId}
          className="peer size-4 cursor-pointer appearance-none rounded-[4px] border border-border-strong bg-surface shadow-xs transition-colors checked:border-accent-500 checked:bg-accent-500 disabled:cursor-not-allowed"
          {...props}
        />
        <Check
          className="pointer-events-none absolute inset-0 m-auto size-3 text-white opacity-0 transition-opacity peer-checked:opacity-100"
          strokeWidth={3}
          aria-hidden
        />
      </span>
      <span className="text-body text-ink">
        {label}
        {description ? (
          <span id={descriptionId} className="mt-0.5 block text-caption text-ink-tertiary">
            {description}
          </span>
        ) : null}
      </span>
    </label>
  );
}
