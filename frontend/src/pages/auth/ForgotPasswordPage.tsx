import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, MailCheck } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { api, errorMessage, usingMocks } from '@/services';
import { AuthLayout, FormAlert, FormSuccess } from '@/layouts/AuthLayout';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { validateEmail } from '@/config/validation';

export function ForgotPasswordPage() {
  useDocumentTitle('Reset your password');
  const [email, setEmail] = useState('');
  const [error, setError] = useState<string | undefined>();
  const [serverError, setServerError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const emailError = validateEmail(email);
    setError(emailError);
    if (emailError) return;

    setSubmitting(true);
    setServerError(null);
    try {
      const result = await api.auth.forgotPassword(email.trim());
      setMessage(result.message);
    } catch (caught) {
      setServerError(errorMessage(caught));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title="Reset your password"
      description="Enter the email address you use for LeadFlow AI and we will send a reset link."
      footer={
        <Link
          to="/login"
          className="inline-flex items-center gap-1.5 font-medium text-accent-600 hover:text-accent-700"
        >
          <ArrowLeft className="size-3.5" strokeWidth={1.75} aria-hidden />
          Back to sign in
        </Link>
      }
    >
      {message ? (
        <div className="space-y-4">
          <div className="flex flex-col items-center rounded-lg border border-border bg-surface p-6 text-center">
            <span className="flex size-10 items-center justify-center rounded-full border border-success-100 bg-success-50 text-success-600">
              <MailCheck className="size-5" strokeWidth={1.75} aria-hidden />
            </span>
            <p className="mt-3 text-h3 text-ink">Check your email</p>
            <p className="mt-1 max-w-sm text-small text-ink-tertiary">{message}</p>
            <p className="mt-3 text-caption text-ink-tertiary">
              Sent to <span className="font-medium text-ink-secondary">{email.trim()}</span>
            </p>
          </div>

          {usingMocks ? (
            <FormSuccess>
              Demo mode does not send email.{' '}
              <Link
                to="/reset-password?token=demo-reset-token"
                className="font-medium underline underline-offset-2"
              >
                Continue to the reset screen
              </Link>
              .
            </FormSuccess>
          ) : (
            <p className="text-caption text-ink-tertiary">
              Email delivery is not connected in this build. In development, the backend writes
              the reset link to its console log. Nothing is sent to the address above.
            </p>
          )}
        </div>
      ) : (
        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          {serverError ? <FormAlert>{serverError}</FormAlert> : null}
          <Input
            label="Email address"
            type="email"
            autoComplete="email"
            placeholder="you@institute.example"
            value={email}
            error={error}
            onChange={(event) => {
              setEmail(event.target.value);
              setError(undefined);
            }}
          />
          <Button type="submit" loading={submitting} className="w-full" size="lg">
            Send reset link
          </Button>
          {usingMocks ? (
            <p className="text-caption text-ink-tertiary">
              Demo mode accepts any valid email address and shows the next screen without sending
              a message.
            </p>
          ) : null}
        </form>
      )}
    </AuthLayout>
  );
}
