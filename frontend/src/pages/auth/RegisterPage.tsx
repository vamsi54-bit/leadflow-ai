import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { useAuth } from '@/auth/auth-context';
import { errorMessage } from '@/services';
import { AuthLayout, FormAlert } from '@/layouts/AuthLayout';
import { PasswordField } from '@/components/products/PasswordField';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { validateRegister, type RegisterForm } from '@/config/validation';

const initial: RegisterForm = {
  name: '',
  organization_name: '',
  email: '',
  password: '',
  confirm_password: '',
};

export function RegisterPage() {
  useDocumentTitle('Create workspace');
  const { register } = useAuth();
  const navigate = useNavigate();
  const [values, setValues] = useState<RegisterForm>(initial);
  const [errors, setErrors] = useState<Partial<Record<keyof RegisterForm, string>>>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const update = (field: keyof RegisterForm, value: string) => {
    setValues((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const nextErrors = validateRegister(values);
    setErrors(nextErrors);
    if (Object.values(nextErrors).some(Boolean)) return;

    setSubmitting(true);
    setServerError(null);
    try {
      await register({
        name: values.name.trim(),
        organization_name: values.organization_name.trim(),
        email: values.email.trim(),
        password: values.password,
      });
      navigate('/app', { replace: true });
    } catch (error) {
      setServerError(errorMessage(error));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title="Create your workspace"
      description="Set up a place for your institute's enquiries. You can change the details later."
      footer={
        <p>
          Already have a workspace?{' '}
          <Link to="/login" className="font-medium text-accent-600 hover:text-accent-700">
            Sign in
          </Link>
        </p>
      }
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {serverError ? <FormAlert>{serverError}</FormAlert> : null}

        <Input
          label="Your name"
          autoComplete="name"
          placeholder="Asha Verma"
          value={values.name}
          error={errors.name}
          onChange={(event) => update('name', event.target.value)}
        />
        <Input
          label="Institute or organisation"
          autoComplete="organization"
          placeholder="Verma Academy"
          value={values.organization_name}
          error={errors.organization_name}
          onChange={(event) => update('organization_name', event.target.value)}
        />
        <Input
          label="Email address"
          type="email"
          autoComplete="email"
          placeholder="you@institute.example"
          value={values.email}
          error={errors.email}
          onChange={(event) => update('email', event.target.value)}
        />
        <PasswordField
          label="Password"
          autoComplete="new-password"
          placeholder="At least 10 characters"
          hint="Use at least 10 characters with one letter and one number."
          value={values.password}
          error={errors.password}
          onChange={(event) => update('password', event.target.value)}
        />
        <PasswordField
          label="Confirm password"
          autoComplete="new-password"
          placeholder="Repeat your password"
          value={values.confirm_password}
          error={errors.confirm_password}
          onChange={(event) => update('confirm_password', event.target.value)}
        />

        <Button type="submit" loading={submitting} className="w-full" size="lg">
          Create workspace
          <ArrowRight className="size-4" strokeWidth={2} aria-hidden />
        </Button>
        <p className="text-caption text-ink-tertiary">
          Your account and empty workspace are created on the server. No sample data is added.
        </p>
      </form>
    </AuthLayout>
  );
}
