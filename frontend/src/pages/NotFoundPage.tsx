import { FileQuestion } from 'lucide-react';
import { Link } from 'react-router-dom';
import { EmptyState } from '@/components/ui/EmptyState';
import { Card } from '@/components/ui/Card';

export function NotFoundPage() {
  return (
    <Card>
      <EmptyState
        icon={<FileQuestion />}
        title="Page not found"
        description="The address you opened does not exist in this workspace."
        action={
          <Link
            to="/app"
            className="text-small font-medium text-accent-600 hover:text-accent-700"
          >
            Return to dashboard
          </Link>
        }
      />
    </Card>
  );
}
