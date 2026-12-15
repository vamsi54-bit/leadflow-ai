import { errorMessage, isApiError } from '@/services';
import { ErrorState } from '@/components/ui/ErrorState';

/** One renderer for every failed query, including the support request id. */
export function QueryError({
  error,
  onRetry,
  title = 'Could not load this page',
}: {
  error: unknown;
  onRetry: () => void;
  title?: string;
}) {
  return (
    <ErrorState
      title={title}
      message={errorMessage(error)}
      requestId={isApiError(error) ? error.requestId : undefined}
      onRetry={onRetry}
    />
  );
}
