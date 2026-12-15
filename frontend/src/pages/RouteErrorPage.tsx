import { isRouteErrorResponse, Link, useRouteError } from 'react-router-dom';
import { Card } from '@/components/ui/Card';
import { EmptyState } from '@/components/ui/EmptyState';
import { Button } from '@/components/ui/Button';
import { CircleAlert } from 'lucide-react';

/**
 * Last-resort renderer for an unhandled route/render failure. It never prints a
 * stack trace to the page; the console keeps the technical details.
 */
export function RouteErrorPage() {
  const error = useRouteError();
  const message = isRouteErrorResponse(error)
    ? `${error.status} ${error.statusText}`
    : error instanceof Error
      ? error.message
      : 'An unexpected error stopped this page from rendering.';

  return (
    <div className="flex min-h-screen items-center justify-center bg-canvas px-4 py-12">
      <Card className="w-full max-w-lg">
        <EmptyState
          icon={<CircleAlert />}
          title="Something went wrong"
          description={message}
          action={
            <div className="flex flex-wrap items-center justify-center gap-2">
              <Button variant="secondary" onClick={() => window.location.reload()}>
                Reload the page
              </Button>
              <Link
                to="/"
                className="inline-flex h-9 items-center rounded-md px-3 text-small font-medium text-accent-600 hover:text-accent-700"
              >
                Back to the homepage
              </Link>
            </div>
          }
        />
      </Card>
    </div>
  );
}
