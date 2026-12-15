import { Loader2 } from 'lucide-react';
import type { ComponentProps } from 'react';
import { cn } from '@/utils/cn';

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'link';
type ButtonSize = 'sm' | 'md' | 'lg';

const base =
  'inline-flex items-center justify-center gap-1.5 rounded-md font-medium whitespace-nowrap ' +
  'transition-colors duration-[120ms] ease-standard select-none ' +
  'disabled:pointer-events-none disabled:opacity-50 aria-busy:cursor-progress';

const variants: Record<ButtonVariant, string> = {
  primary: 'bg-accent-500 text-white shadow-xs hover:bg-accent-600 active:bg-accent-700',
  secondary:
    'border border-border-strong bg-surface text-ink shadow-xs hover:bg-surface-subtle active:bg-surface-sunken',
  ghost: 'text-ink-secondary hover:bg-surface-sunken hover:text-ink active:bg-border',
  danger: 'bg-danger-600 text-white shadow-xs hover:bg-danger-700',
  link: 'h-auto px-0 text-accent-600 hover:text-accent-700 hover:underline underline-offset-4',
};

const sizes: Record<ButtonSize, string> = {
  sm: 'h-8 px-3 text-small',
  md: 'h-9 px-3.5 text-body',
  lg: 'h-10 px-4 text-body',
};

const iconSizes: Record<ButtonSize, string> = {
  sm: 'size-8 p-0',
  md: 'size-9 p-0',
  lg: 'size-10 p-0',
};

export type ButtonProps = ComponentProps<'button'> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
  /** Shows a spinner, keeps the label in place, and sets aria-busy. */
  loading?: boolean;
  /** Square button with no label. Requires aria-label. */
  iconOnly?: boolean;
};

export function Button({
  variant = 'primary',
  size = 'md',
  loading = false,
  iconOnly = false,
  className,
  children,
  disabled,
  type = 'button',
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={cn(
        base,
        variants[variant],
        variant !== 'link' && (iconOnly ? iconSizes[size] : sizes[size]),
        className,
      )}
      disabled={disabled ?? loading}
      aria-busy={loading || undefined}
      {...props}
    >
      {loading ? <Loader2 className="size-4 animate-spin" strokeWidth={1.75} aria-hidden /> : null}
      {children}
    </button>
  );
}
