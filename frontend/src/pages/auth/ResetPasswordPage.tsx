import { useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { api, errorMessage } from '@/services';
import { AuthLayout, FormAlert } from '@/layouts/AuthLayout';
import { PasswordField } from '@/components/products/PasswordField';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { validateReset, type ResetForm } from '@/config/validation';

export function ResetPasswordPage() {
  useDocumentTitle('Choose a new password');
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token') ?? '';
  const [values, setValues] = useState<ResetForm>({
    token,
    password: '',
    confirm_password: '',
  });
  const [errors, setErrors] = useState<Partial<Record<keyof ResetForm, string>>>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const nextErrors = validateReset(values);
    setErrors(nextErrors);
    if (Object.values(nextErrors).some(Boolean)) return;

    setSubmitting(true);
    setServerError(null);
    try {
      await api.auth.resetPassword(token, values.password);
      setDone(true);
    } catch (caught) {
      setServerError(errorMessage(caught));
    } finally {
      setSubmitting(false);
    }
  };

  if (!token) {
    return (
      <AuthLayout
        title="This link is incomplete"
        description="A password reset link needs its token. Request a new link to continue."
        footer={
          <Link to="/login" className="font-medium text-accent-600 hover:text-accent-700">
            Back to sign in
          </Link>
        }
      >
        <Link
          to="/forgot-password"
          className="inline-flex h-10 w-full items-center justify-center rounded-md bg-accent-500 px-4 text-body font-medium text-white shadow-xs transition-colors hover:bg-accent-600"
        >
          Request a new link
        </Link>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      title="Choose a new password"
      description="Use at least 10 characters with one letter and one number."
      footer={
        <Link to="/login" className="font-medium text-accent-600 hover:text-accent-700">
          Back to sign in
        </Link>
      }
    >
      {done ? (
        <div className="space-y-4">
          <div className="rounded-lg border border-success-100 bg-success-50 p-4">
            <p className="text-h3 text-ink">Password updated</p>
            <p className="mt-1 text-small text-success-700">
              You can now sign in with your new password.
            </p>
          </div>
          <Link
            to="/login"
            className="inline-flex h-10 w-full items-center justify-center gap-1.5 rounded-md bg-accent-500 px-4 text-body font-medium text-white shadow-xs transition-colors hover:bg-accent-600"
          >
            Sign in
            <ArrowRight className="size-4" strokeWidth={2} aria-hidden />
          </Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          {serverError ? <FormAlert>{serverError}</FormAlert> : null}
          <PasswordField
            label="New password"
            autoComplete="new-password"
            value={values.password}
            error={errors.password}
            onChange={(event) => {
              setValues((current) => ({ ...current, password: event.target.value }));
              setErrors((current) => ({ ...current, password: undefined }));
            }}
          />
          <PasswordField
            label="Confirm new password"
            autoComplete="new-password"
            value={values.confirm_password}
            error={errors.confirm_password}
            onChange={(event) => {
              setValues((current) => ({ ...current, confirm_password: event.target.value }));
              setErrors((current) => ({ ...current, confirm_password: undefined }));
            }}
          />
          <Button type="submit" loading={submitting} className="w-full" size="lg">
            Update password
          </Button>
        </form>
      )}
    </AuthLayout>
  );
}
