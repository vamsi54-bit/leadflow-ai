import { Loader2 } from 'lucide-react';
import type { ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '@/auth/auth-context';

function AuthLoading() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <p className="flex items-center gap-2 text-small text-ink-tertiary" role="status">
        <Loader2 className="size-4 animate-spin" strokeWidth={1.75} aria-hidden />
        Checking your session…
      </p>
    </div>
  );
}

/** Blocks the product tree until the stored session is confirmed. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const location = useLocation();

  if (status === 'loading') return <AuthLoading />;
  if (status === 'anonymous') {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  }
  return <>{children}</>;
}

/** Keeps a signed-in person out of the login and registration screens. */
export function PublicOnly({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  if (status === 'loading') return <AuthLoading />;
  if (status === 'authenticated') return <Navigate to="/app" replace />;
  return <>{children}</>;
}
