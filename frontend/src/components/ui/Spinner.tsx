import { Loader2 } from 'lucide-react';
import { cn } from '@/utils/cn';

export function Spinner({
  className,
  label = 'Loading',
}: {
  className?: string;
  label?: string;
}) {
  return (
    <span className={cn('inline-flex items-center gap-2 text-small text-ink-tertiary', className)}>
      <Loader2 className="size-4 animate-spin" strokeWidth={1.75} aria-hidden />
      <span className="sr-only">{label}</span>
    </span>
  );
}
