import { useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { useAuth } from '@/auth/auth-context';
import { errorMessage, usingMocks } from '@/services';
import { AuthLayout, FormAlert } from '@/layouts/AuthLayout';
import { PasswordField } from '@/components/products/PasswordField';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { DEMO_EMAIL, DEMO_PASSWORD } from '@/config/domain';
import { validateLogin } from '@/config/validation';

export function LoginPage() {
  useDocumentTitle('Sign in');
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [values, setValues] = useState({ email: '', password: '' });
  const [errors, setErrors] = useState<Partial<Record<'email' | 'password', string>>>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const requested =
    typeof (location.state as { from?: unknown } | null)?.from === 'string' &&
    (location.state as { from: string }).from.startsWith('/')
      ? (location.state as { from: string }).from
      : '/app';

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const nextErrors = validateLogin(values);
    setErrors(nextErrors);
    if (Object.values(nextErrors).some(Boolean)) return;

    setSubmitting(true);
    setServerError(null);
    try {
      await login(values);
      navigate(requested, { replace: true });
    } catch (error) {
      setServerError(errorMessage(error));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title="Welcome back"
      description="Sign in to pick up the enquiries and follow-ups waiting for you."
      footer={
        <p>
          New to LeadFlow AI?{' '}
          <Link to="/register" className="font-medium text-accent-600 hover:text-accent-700">
            Create a workspace
          </Link>
        </p>
      }
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {serverError ? <FormAlert>{serverError}</FormAlert> : null}

        <Input
          label="Email address"
          type="email"
          autoComplete="email"
          placeholder="you@institute.example"
          value={values.email}
          error={errors.email}
          onChange={(event) => {
            setValues((current) => ({ ...current, email: event.target.value }));
            setErrors((current) => ({ ...current, email: undefined }));
          }}
        />
        <PasswordField
          label="Password"
          autoComplete="current-password"
          placeholder="Enter your password"
          value={values.password}
          error={errors.password}
          onChange={(event) => {
            setValues((current) => ({ ...current, password: event.target.value }));
            setErrors((current) => ({ ...current, password: undefined }));
          }}
        />

        <div className="flex items-center justify-between gap-3">
          <span className="text-caption text-ink-tertiary">
            Sessions are stored in this browser only.
          </span>
          <Link
            to="/forgot-password"
            className="shrink-0 text-small font-medium text-accent-600 hover:text-accent-700"
          >
            Forgot password?
          </Link>
        </div>

        <Button type="submit" loading={submitting} className="w-full" size="lg">
          Sign in
          <ArrowRight className="size-4" strokeWidth={2} aria-hidden />
        </Button>
      </form>

      {usingMocks ? (
        <div className="mt-6 rounded-lg border border-border bg-surface-subtle p-4">
          <p className="text-label font-medium text-ink">Demo workspace</p>
          <p className="mt-1 text-caption text-ink-tertiary">
            Sign in as the demo owner to explore Verma Academy, a workspace seeded with fictional
            enquiries.
          </p>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setValues({ email: DEMO_EMAIL, password: DEMO_PASSWORD });
                setErrors({});
                setServerError(null);
              }}
            >
              Use demo credentials
            </Button>
            <span className="font-mono text-caption text-ink-tertiary">
              {DEMO_EMAIL} · {DEMO_PASSWORD}
            </span>
          </div>
        </div>
      ) : null}
    </AuthLayout>
  );
}
