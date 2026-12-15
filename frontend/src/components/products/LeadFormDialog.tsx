import { useEffect, useId, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { Input } from '@/components/ui/Input';
import { Select } from '@/components/ui/Select';
import { Textarea } from '@/components/ui/Textarea';
import { useToast } from '@/components/ui/toast-context';
import { api, errorMessage, isApiError } from '@/services';
import {
  CONTACT_METHOD_OPTIONS,
  COURSE_SUGGESTIONS,
  LEAD_PRIORITY_OPTIONS,
  LEAD_SOURCE_OPTIONS,
  LEAD_STATUS_LABELS,
  LEAD_STATUS_OPTIONS,
  LEAD_TRANSITIONS,
} from '@/config/domain';
import { validateEmail, validatePhone } from '@/config/validation';
import type {
  ContactMethod,
  Lead,
  LeadPriority,
  LeadSource,
  LeadStatus,
  Owner,
} from '@/types/api';

type FormState = {
  name: string;
  email: string;
  phone: string;
  course_interest: string;
  source: LeadSource;
  priority: LeadPriority;
  owner_id: string;
  preferred_contact_method: ContactMethod | '';
  status: LeadStatus;
  message: string;
};

function initialFor(lead: Lead | null, owners: Owner[], fallbackOwnerId?: string): FormState {
  return {
    name: lead?.name ?? '',
    email: lead?.email ?? '',
    phone: lead?.phone ?? '',
    course_interest: lead?.course_interest ?? '',
    source: lead?.source ?? 'phone',
    priority: lead?.priority ?? 'medium',
    owner_id: lead?.owner_id ?? fallbackOwnerId ?? owners[0]?.id ?? '',
    preferred_contact_method: lead?.preferred_contact_method ?? '',
    status: lead?.status ?? 'new',
    message: lead?.message ?? '',
  };
}

export function LeadFormDialog({
  open,
  onClose,
  lead,
  owners,
  onSaved,
}: {
  open: boolean;
  onClose: () => void;
  lead: Lead | null;
  owners: Owner[];
  onSaved: (lead: Lead, mode: 'created' | 'updated') => void;
}) {
  const formId = useId();
  const { toast } = useToast();
  const [values, setValues] = useState<FormState>(() => initialFor(lead, owners));
  const [errors, setErrors] = useState<Partial<Record<keyof FormState, string>>>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [conflictLeadId, setConflictLeadId] = useState<string | null>(null);
  const [allowDuplicate, setAllowDuplicate] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!open) return;
    setValues(initialFor(lead, owners));
    setErrors({});
    setServerError(null);
    setConflictLeadId(null);
    setAllowDuplicate(false);
    setSubmitting(false);
  }, [open, lead, owners]);

  const update = <K extends keyof FormState>(field: K, value: FormState[K]) => {
    setValues((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
    setServerError(null);
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const nextErrors: Partial<Record<keyof FormState, string>> = {};
    if (!values.name.trim()) nextErrors.name = 'Enter the lead’s name.';
    if (!values.email.trim() && !values.phone.trim()) {
      nextErrors.email = 'Add an email address or a phone number.';
      nextErrors.phone = 'Add an email address or a phone number.';
    }
    if (values.email.trim()) nextErrors.email = validateEmail(values.email);
    if (values.phone.trim()) nextErrors.phone = validatePhone(values.phone);
    setErrors(nextErrors);
    if (Object.values(nextErrors).some(Boolean)) return;

    setSubmitting(true);
    setServerError(null);
    try {
      const payload = {
        name: values.name.trim(),
        email: values.email.trim() || null,
        phone: values.phone.trim() || null,
        course_interest: values.course_interest.trim() || null,
        preferred_contact_method: values.preferred_contact_method || null,
        message: values.message.trim() || null,
        priority: values.priority,
        owner_id: values.owner_id || undefined,
      };
      if (lead) {
        const saved = await api.leads.update(lead.id, {
          ...payload,
          status: values.status,
        });
        toast({ tone: 'success', title: 'Lead updated', description: saved.name });
        onSaved(saved, 'updated');
      } else {
        const saved = await api.leads.create(
          { ...payload, source: values.source },
          { allow_duplicate: allowDuplicate },
        );
        toast({ tone: 'success', title: 'Lead added', description: saved.name });
        onSaved(saved, 'created');
      }
      onClose();
    } catch (error) {
      if (isApiError(error) && error.status === 409) {
        const details = error.details as { lead_id?: string } | null;
        setConflictLeadId(details?.lead_id ?? null);
      }
      setServerError(errorMessage(error));
    } finally {
      setSubmitting(false);
    }
  };

  const statusOptions = lead
    ? [
        { value: lead.status, label: `${LEAD_STATUS_LABELS[lead.status]} (current)` },
        ...LEAD_TRANSITIONS[lead.status].map((status) => ({
          value: status,
          label: LEAD_STATUS_LABELS[status],
        })),
      ]
    : LEAD_STATUS_OPTIONS;

  return (
    <Dialog
      open={open}
      onClose={onClose}
      size="lg"
      title={lead ? 'Edit lead' : 'Add a lead'}
      description={
        lead
          ? 'Update the contact details, owner or pipeline state.'
          : 'Record an enquiry taken by phone, at the front desk or in person.'
      }
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" form={formId} loading={submitting}>
            {lead ? 'Save changes' : 'Add lead'}
          </Button>
        </>
      }
    >
      <form id={formId} onSubmit={handleSubmit} noValidate className="space-y-4">
        {serverError ? (
          <div
            className="rounded-md border border-danger-100 bg-danger-50 px-3 py-2 text-small text-danger-700"
            role="alert"
          >
            <p>{serverError}</p>
            {conflictLeadId ? (
              <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1">
                <Link
                  to={`/app/leads/${conflictLeadId}`}
                  className="font-medium underline underline-offset-2"
                  onClick={onClose}
                >
                  Open the existing lead
                </Link>
                {!lead ? (
                  <label className="inline-flex items-center gap-1.5 text-caption">
                    <input
                      type="checkbox"
                      checked={allowDuplicate}
                      onChange={(event) => setAllowDuplicate(event.target.checked)}
                      className="size-3.5 accent-accent-500"
                    />
                    Save as a separate lead
                  </label>
                ) : null}
              </div>
            ) : null}
          </div>
        ) : null}

        <div className="grid gap-4 sm:grid-cols-2">
          <Input
            label="Name"
            required
            autoFocus
            value={values.name}
            error={errors.name}
            onChange={(event) => update('name', event.target.value)}
            placeholder="Ananya Sharma"
            className="sm:col-span-2"
          />
          <Input
            label="Email"
            type="email"
            value={values.email}
            error={errors.email}
            onChange={(event) => update('email', event.target.value)}
            placeholder="name@example.com"
          />
          <Input
            label="Phone"
            type="tel"
            value={values.phone}
            error={errors.phone}
            onChange={(event) => update('phone', event.target.value)}
            placeholder="+91 98…"
          />
          <Input
            label="Course interest"
            list={`${formId}-courses`}
            value={values.course_interest}
            onChange={(event) => update('course_interest', event.target.value)}
            placeholder="JEE Advanced"
          />
          <datalist id={`${formId}-courses`}>
            {COURSE_SUGGESTIONS.map((course) => (
              <option key={course} value={course} />
            ))}
          </datalist>
          <Select
            label="Source"
            options={LEAD_SOURCE_OPTIONS}
            value={values.source}
            disabled={Boolean(lead)}
            hint={lead ? 'The source cannot be changed after creation.' : undefined}
            onChange={(event) => update('source', event.target.value as LeadSource)}
          />
          <Select
            label="Priority"
            options={LEAD_PRIORITY_OPTIONS}
            value={values.priority}
            onChange={(event) => update('priority', event.target.value as LeadPriority)}
          />
          <Select
            label="Owner"
            options={owners.map((owner) => ({ value: owner.id, label: owner.name }))}
            value={values.owner_id}
            onChange={(event) => update('owner_id', event.target.value)}
          />
          <Select
            label="Preferred contact"
            options={[{ value: '', label: 'Not specified' }, ...CONTACT_METHOD_OPTIONS]}
            value={values.preferred_contact_method}
            onChange={(event) =>
              update('preferred_contact_method', event.target.value as ContactMethod | '')
            }
          />
          {lead ? (
            <Select
              label="Status"
              options={statusOptions}
              value={values.status}
              onChange={(event) => update('status', event.target.value as LeadStatus)}
              hint="Only valid pipeline transitions are offered."
              className="sm:col-span-2"
            />
          ) : null}
          <Textarea
            label="Message or context"
            rows={3}
            value={values.message}
            onChange={(event) => update('message', event.target.value)}
            placeholder="What did they ask about?"
            className="sm:col-span-2"
          />
        </div>
      </form>
    </Dialog>
  );
}
