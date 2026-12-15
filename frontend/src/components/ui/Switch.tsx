import { useId, type ReactNode } from 'react';
import { cn } from '@/utils/cn';

export type SwitchProps = {
  id?: string;
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  label: ReactNode;
  description?: string;
  disabled?: boolean;
  className?: string;
};

/**
 * A real button with role="switch": keyboard operable with Space/Enter,
 * announced correctly, and not dependent on a hidden checkbox hack.
 */
export function Switch({
  id,
  checked,
  onCheckedChange,
  label,
  description,
  disabled,
  className,
}: SwitchProps) {
  const generatedId = useId();
  const fieldId = id ?? generatedId;
  const descriptionId = description ? `${fieldId}-description` : undefined;
  const labelId = `${fieldId}-label`;

  return (
    <div className={cn('flex items-start justify-between gap-4', className)}>
      <div>
        <span id={labelId} className="block text-body text-ink">
          {label}
        </span>
        {description ? (
          <span id={descriptionId} className="mt-0.5 block text-caption text-ink-tertiary">
            {description}
          </span>
        ) : null}
      </div>
      <button
        id={fieldId}
        type="button"
        role="switch"
        aria-checked={checked}
        aria-labelledby={labelId}
        aria-describedby={descriptionId}
        disabled={disabled}
        onClick={() => onCheckedChange(!checked)}
        className={cn(
          'relative mt-0.5 inline-flex h-5 w-9 shrink-0 items-center rounded-full border transition-colors duration-[120ms]',
          checked
            ? 'border-accent-500 bg-accent-500'
            : 'border-border-strong bg-surface-sunken hover:bg-border',
          disabled && 'cursor-not-allowed opacity-50',
        )}
      >
        <span
          className={cn(
            'pointer-events-none block size-3.5 rounded-full bg-white shadow-xs transition-transform duration-[120ms] ease-standard',
            checked ? 'translate-x-[18px]' : 'translate-x-[3px]',
          )}
        />
      </button>
    </div>
  );
}
