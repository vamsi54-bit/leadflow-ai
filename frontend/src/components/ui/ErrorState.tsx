import { TriangleAlert } from 'lucide-react';
import { cn } from '@/utils/cn';
import { Button } from './Button';

export function ErrorState({
  title,
  message,
  requestId,
  onRetry,
  className,
}: {
  title: string;
  message: string;
  requestId?: string;
  onRetry?: () => void;
  className?: string;
}) {
  return (
    <div className={cn('flex flex-col items-center px-6 py-12 text-center', className)} role="alert">
      <span className="flex size-10 items-center justify-center rounded-full border border-danger-100 bg-danger-50 text-danger-600">
        <TriangleAlert className="size-5" strokeWidth={1.75} aria-hidden />
      </span>
      <p className="mt-3 text-h3 text-ink">{title}</p>
      <p className="mt-1 max-w-sm text-small text-ink-tertiary">{message}</p>
      {onRetry ? (
        <Button variant="secondary" size="sm" className="mt-4" onClick={onRetry}>
          Try again
        </Button>
      ) : null}
      {requestId ? (
        <p className="mt-3 text-caption text-ink-tertiary">Request {requestId}</p>
      ) : null}
    </div>
  );
}
