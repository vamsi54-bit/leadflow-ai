import { useState, type FormEvent } from 'react';
import { CheckCircle2, Clock3, MessageSquareText, PhoneOutgoing } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { Brand } from '@/components/shell/Brand';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Select } from '@/components/ui/Select';
import { Textarea } from '@/components/ui/Textarea';
import { Skeleton } from '@/components/ui/Skeleton';
import { ErrorState } from '@/components/ui/ErrorState';
import { QueryError } from '@/components/products/QueryError';
import { useAsync } from '@/hooks/useAsync';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { api, errorMessage, isApiError } from '@/services';
import { CONTACT_METHOD_OPTIONS, COURSE_SUGGESTIONS } from '@/config/domain';
import { emptyEnquiry, cleanEnquiry, hasErrors, validateEnquiry } from '@/config/validation';
import type { EnquiryResult } from '@/types/api';
import { formatDateTime } from '@/utils/format';

type FormValues = typeof emptyEnquiry;

export function PublicEnquiryPage() {
  const { formKey = '' } = useParams<{ formKey: string }>();
  const form = useAsync(() => api.publicForm.get(formKey), [formKey]);
  useDocumentTitle('Enquire');

  const [values, setValues] = useState<FormValues>(emptyEnquiry);
  const [errors, setErrors] = useState<Partial<Record<keyof FormValues, string>>>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<EnquiryResult | null>(null);

  const update = (field: keyof FormValues, value: string) => {
    setValues((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const nextErrors = validateEnquiry(values);
    setErrors(nextErrors);
    if (hasErrors(nextErrors)) return;

    setSubmitting(true);
    setServerError(null);
    try {
      const response = await api.publicForm.submit(formKey, cleanEnquiry(values));
      setResult(response);
    } catch (error) {
      setServerError(errorMessage(error));
    } finally {
      setSubmitting(false);
    }
  };

  const displayName = form.data?.organization.display_name;

  return (
    <div className="flex min-h-full flex-col bg-canvas">
      <header className="border-b border-border bg-canvas">
        <div className="mx-auto flex h-16 w-full max-w-[980px] items-center justify-between gap-4 px-4 sm:px-6">
          <Brand />
          <Link to="/" className="text-small text-ink-tertiary hover:text-ink">
            What is LeadFlow AI?
          </Link>
        </div>
      </header>

      <main className="flex-1 px-4 py-8 sm:px-6 sm:py-12">
        <div className="mx-auto grid w-full max-w-[980px] gap-6 lg:grid-cols-[1.15fr_0.85fr]">
          <section className="rounded-xl border border-border bg-surface p-5 shadow-xs sm:p-7">
            {form.loading ? (
              <div className="space-y-4">
                <Skeleton className="h-7 w-2/3" />
                <Skeleton className="h-4 w-full" />
                <Skeleton className="h-9 w-full" />
                <Skeleton className="h-9 w-full" />
                <Skeleton className="h-24 w-full" />
              </div>
            ) : form.error ? (
              isApiError(form.error) && form.error.status === 404 ? (
                <ErrorState
                  title="This enquiry form is not available"
                  message="The link may be incomplete or the form may have been closed. Contact the institute directly if you need to reach them."
                />
              ) : (
                <QueryError
                  error={form.error}
                  onRetry={form.refresh}
                  title="Could not open the enquiry form"
                />
              )
            ) : result ? (
              <div>
                <span className="flex size-10 items-center justify-center rounded-full border border-success-100 bg-success-50 text-success-600">
                  <CheckCircle2 className="size-5" strokeWidth={1.75} aria-hidden />
                </span>
                <h1 className="mt-3 text-h1 text-ink">
                  {result.duplicate ? 'Your message was added' : 'Enquiry received'}
                </h1>
                <p className="mt-2 text-small text-ink-secondary">
                  {result.duplicate
                    ? 'We matched this to your earlier enquiry, so a counsellor already has your details. Your new message is on the same record.'
                    : `Thank you. ${displayName ?? 'The institute'} will review your enquiry and a counsellor will contact you using the details you provided.`}
                </p>
                <dl className="mt-5 grid gap-3 rounded-lg border border-border bg-surface-subtle p-4 sm:grid-cols-2">
                  <div>
                    <dt className="text-caption text-ink-tertiary">Reference</dt>
                    <dd className="mt-0.5 font-mono text-small font-medium text-ink">
                      {result.reference}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-caption text-ink-tertiary">Received</dt>
                    <dd className="mt-0.5 text-small text-ink">{formatDateTime(result.received_at)}</dd>
                  </div>
                </dl>
                <p className="mt-4 text-caption text-ink-tertiary">
                  Keep the reference if you need to follow up. This form records your enquiry but
                  does not send email or SMS confirmations.
                </p>
                <Button
                  variant="secondary"
                  className="mt-5"
                  onClick={() => {
                    setResult(null);
                    setValues(emptyEnquiry);
                    setErrors({});
                  }}
                >
                  Send another enquiry
                </Button>
              </div>
            ) : (
              <>
                <p className="text-caption font-medium tracking-[0.1em] text-accent-600 uppercase">
                  {displayName ?? 'Enquiry form'}
                </p>
                <h1 className="mt-1.5 text-h1 text-ink">Tell us what you are preparing for</h1>
                <p className="mt-2 text-small text-ink-secondary">
                  {form.data?.intro ??
                    'Leave your details and the institute will get back to you.'}
                </p>

                <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
                  {serverError ? (
                    <p
                      className="rounded-md border border-danger-100 bg-danger-50 px-3 py-2 text-small text-danger-700"
                      role="alert"
                    >
                      {serverError}
                    </p>
                  ) : null}

                  <Input
                    label="Student or parent name"
                    autoComplete="name"
                    required
                    value={values.name}
                    error={errors.name}
                    onChange={(event) => update('name', event.target.value)}
                  />

                  <div className="grid gap-4 sm:grid-cols-2">
                    <Input
                      label="Email address"
                      type="email"
                      autoComplete="email"
                      inputMode="email"
                      value={values.email}
                      error={errors.email}
                      onChange={(event) => update('email', event.target.value)}
                    />
                    <Input
                      label="Phone number"
                      type="tel"
                      autoComplete="tel"
                      inputMode="tel"
                      placeholder="+91 98…"
                      value={values.phone}
                      error={errors.phone}
                      onChange={(event) => update('phone', event.target.value)}
                    />
                  </div>
                  <p className="-mt-2 text-caption text-ink-tertiary">
                    Add an email address or a phone number so the institute can reply.
                  </p>

                  <div className="grid gap-4 sm:grid-cols-2">
                    <Select
                      label="Course of interest"
                      options={[
                        { value: '', label: 'Not sure yet' },
                        ...(form.data?.course_suggestions ?? COURSE_SUGGESTIONS).map((course) => ({
                          value: course,
                          label: course,
                        })),
                      ]}
                      value={values.course_interest}
                      onChange={(event) => update('course_interest', event.target.value)}
                    />
                    <Select
                      label="Preferred contact"
                      options={[
                        { value: '', label: 'Any' },
                        ...CONTACT_METHOD_OPTIONS,
                      ]}
                      value={values.preferred_contact_method}
                      onChange={(event) =>
                        update('preferred_contact_method', event.target.value)
                      }
                    />
                  </div>

                  <Textarea
                    label="Anything else?"
                    hint="Batch preferences, timing, a question about fees — anything that helps."
                    rows={4}
                    maxLength={2000}
                    value={values.message}
                    error={errors.message}
                    onChange={(event) => update('message', event.target.value)}
                  />
                  <p className="-mt-2 text-right text-caption text-ink-tertiary tabular">
                    {values.message.length}/2000
                  </p>

                  <div className="sr-only" aria-hidden>
                    <label htmlFor="enquiry-company">Company</label>
                    <input
                      id="enquiry-company"
                      name="company"
                      tabIndex={-1}
                      autoComplete="off"
                      value={values.honeypot}
                      onChange={(event) => update('honeypot', event.target.value)}
                    />
                  </div>

                  <Button type="submit" loading={submitting} className="w-full" size="lg">
                    Send enquiry
                  </Button>
                  <p className="text-caption text-ink-tertiary">
                    By sending this form you agree to be contacted about your enquiry. Your
                    details are saved in the institute&apos;s LeadFlow workspace.
                  </p>
                </form>
              </>
            )}
          </section>

          <aside className="space-y-3">
            <div className="rounded-xl border border-border bg-surface p-5 shadow-xs">
              <p className="text-label font-medium text-ink">What happens next</p>
              <ol className="mt-3 space-y-3">
                {[
                  {
                    icon: MessageSquareText,
                    title: 'Your enquiry is recorded',
                    body: 'It appears in the institute\u2019s lead list with the course and contact preference you chose.',
                  },
                  {
                    icon: PhoneOutgoing,
                    title: 'A counsellor follows up',
                    body: 'Someone from the admissions team contacts you using your preferred method.',
                  },
                  {
                    icon: Clock3,
                    title: 'Your enquiry is recorded',
                    body: 'A person reviews it and follows up. Automated emails are clearly logged, so you can always tell what was sent.',
                  },
                ].map((step) => (
                  <li key={step.title} className="flex gap-3">
                    <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-md bg-surface-sunken text-ink-secondary">
                      <step.icon className="size-3.5" strokeWidth={1.75} aria-hidden />
                    </span>
                    <div>
                      <p className="text-small font-medium text-ink">{step.title}</p>
                      <p className="mt-0.5 text-caption text-ink-tertiary">{step.body}</p>
                    </div>
                  </li>
                ))}
              </ol>
            </div>
            <p className="px-1 text-caption text-ink-tertiary">
              If this is urgent, call the institute directly. This form is not monitored in real
              time.
            </p>
          </aside>
        </div>
      </main>

      <footer className="border-t border-border px-4 py-5">
        <div className="mx-auto flex w-full max-w-[980px] flex-wrap items-center justify-between gap-2 text-caption text-ink-tertiary">
          <span>Enquiry form · {displayName ?? 'Coaching institute'}</span>
          <span>Powered by LeadFlow AI</span>
        </div>
      </footer>
    </div>
  );
}
