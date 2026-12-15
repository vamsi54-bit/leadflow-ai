import { ArrowLeft } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { ReactNode } from 'react';
import { EmptyState } from '@/components/ui/EmptyState';
import { Card } from '@/components/ui/Card';

/**
 * Honest placeholder for routes that are implemented in Phase 3.
 * It is a real page, not a disabled control or a broken link.
 */
export function PlaceholderPage({
  title,
  description,
  icon,
  phase = 3,
}: {
  title: string;
  description: string;
  icon: ReactNode;
  phase?: number;
}) {
  return (
    <div>
      <div className="mb-6">
        <h2 className="text-h1 text-ink">{title}</h2>
        <p className="mt-1 max-w-2xl text-body text-ink-secondary">{description}</p>
      </div>

      <Card>
        <EmptyState
          icon={icon}
          title={`This page is scheduled for Phase ${phase}`}
          description="The application shell, design tokens and the components this page needs are already in place. Building the page now would mean inventing functionality before the data layer exists."
          action={
            <Link
              to="/app"
              className="inline-flex items-center gap-1.5 text-small font-medium text-accent-600 hover:text-accent-700"
            >
              <ArrowLeft className="size-4" strokeWidth={1.75} aria-hidden />
              Back to dashboard
            </Link>
          }
        />
      </Card>
    </div>
  );
}
