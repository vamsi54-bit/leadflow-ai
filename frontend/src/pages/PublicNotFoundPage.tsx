import { Link } from 'react-router-dom';
import { Compass } from 'lucide-react';
import { MarketingLayout } from '@/layouts/MarketingLayout';
import { Card } from '@/components/ui/Card';
import { EmptyState } from '@/components/ui/EmptyState';

/** The public 404. Keeps the marketing frame so a mistyped link still feels intentional. */
export function PublicNotFoundPage() {
  return (
    <MarketingLayout>
      <div className="mx-auto max-w-3xl px-4 py-24 sm:px-6 lg:px-8">
        <Card>
          <EmptyState
            icon={<Compass />}
            title="This page does not exist"
            description="The address may be out of date. Start again from the homepage, or open the workspace."
            action={
              <div className="flex flex-wrap items-center justify-center gap-3">
                <Link
                  to="/"
                  className="inline-flex h-9 items-center rounded-md bg-accent-600 px-4 text-small font-medium text-white shadow-xs hover:bg-accent-700"
                >
                  Go to the homepage
                </Link>
                <Link
                  to="/app"
                  className="inline-flex h-9 items-center rounded-md border border-border-strong bg-surface px-4 text-small font-medium text-ink shadow-xs hover:bg-surface-subtle"
                >
                  Open the workspace
                </Link>
              </div>
            }
          />
        </Card>
      </div>
    </MarketingLayout>
  );
}
