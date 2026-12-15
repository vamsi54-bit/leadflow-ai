import { useEffect, useId, useState, type FormEvent } from 'react';
import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { Select } from '@/components/ui/Select';
import { Textarea } from '@/components/ui/Textarea';
import { useToast } from '@/components/ui/toast-context';
import { api, errorMessage } from '@/services';
import type { FollowUp, Lead, Owner } from '@/types/api';
import {
  addDays,
  defaultFollowUpDate,
  toDateTimeInput,
} from '@/utils/format';

function tomorrowAt(hour: number): string {
  const date = addDays(new Date(), 1);
  date.setHours(hour, 0, 0, 0);
  return toDateTimeInput(date);
}

export function FollowUpDialog({
  open,
  onClose,
  lead,
  existing,
  owners,
  onSaved,
}: {
  open: boolean;
  onClose: () => void;
  lead: Pick<Lead, 'id' | 'name' | 'owner_id'>;
  existing?: FollowUp | null;
  owners: Owner[];
  onSaved: () => void;
}) {
  const formId = useId();
  const { toast } = useToast();
  const [dueAt, setDueAt] = useState(defaultFollowUpDate());
  const [notes, setNotes] = useState('');
  const [assignedTo, setAssignedTo] = useState(lead.owner_id);
  const [error, setError] = useState<string | null>(null);
  const [fieldError, setFieldError] = useState<string | undefined>();
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!open) return;
    setDueAt(existing ? toDateTimeInput(new Date(existing.due_at)) : defaultFollowUpDate());
    setNotes(existing?.notes ?? '');
    setAssignedTo(existing?.assigned_to ?? lead.owner_id);
    setError(null);
    setFieldError(undefined);
    setSubmitting(false);
  }, [open, existing, lead.owner_id]);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!dueAt) {
      setFieldError('Choose a date and time.');
      return;
    }
    if (new Date(dueAt).getTime() < Date.now() + 5 * 60_000) {
      setFieldError('Choose a time at least five minutes from now.');
      return;
    }
    setSubmitting(true);
    setError(null);
    setFieldError(undefined);
    try {
      const dueIso = new Date(dueAt).toISOString();
      if (existing) {
        await api.followUps.update(existing.id, {
          due_at: dueIso,
          notes: notes.trim() || null,
          assigned_to: assignedTo || null,
        });
        toast({ tone: 'success', title: 'Follow-up rescheduled' });
      } else {
        await api.followUps.create({
          lead_id: lead.id,
          due_at: dueIso,
          notes: notes.trim() || null,
          assigned_to: assignedTo || null,
        });
        toast({ tone: 'success', title: 'Follow-up scheduled', description: lead.name });
      }
      onSaved();
      onClose();
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={existing ? 'Reschedule follow-up' : 'Schedule a follow-up'}
      description={`One pending follow-up per lead. This one is for ${lead.name}.`}
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" form={formId} loading={submitting}>
            {existing ? 'Save new time' : 'Schedule follow-up'}
          </Button>
        </>
      }
    >
      <form id={formId} onSubmit={handleSubmit} noValidate className="space-y-4">
        {error ? (
          <p
            className="rounded-md border border-danger-100 bg-danger-50 px-3 py-2 text-small text-danger-700"
            role="alert"
          >
            {error}
          </p>
        ) : null}

        <div>
          <label htmlFor={`${formId}-due`} className="block text-label font-medium text-ink">
            Due date and time <span className="font-normal text-ink-tertiary">(required)</span>
          </label>
          <input
            id={`${formId}-due`}
            type="datetime-local"
            value={dueAt}
            onChange={(event) => {
              setDueAt(event.target.value);
              setFieldError(undefined);
            }}
            aria-invalid={fieldError ? true : undefined}
            aria-describedby={fieldError ? `${formId}-due-message` : undefined}
            className="mt-1.5 h-9 w-full rounded-md border border-border-strong bg-surface px-3 text-body text-ink shadow-xs focus:border-accent-500"
          />
          {fieldError ? (
            <p id={`${formId}-due-message`} className="mt-1 text-caption text-danger-600" role="alert">
              {fieldError}
            </p>
          ) : null}
          <div className="mt-2 flex flex-wrap gap-1.5">
            {[
              { label: 'Tomorrow, 10 am', value: tomorrowAt(10) },
              { label: 'Tomorrow, 4 pm', value: tomorrowAt(16) },
              {
                label: 'In three days',
                value: (() => {
                  const date = addDays(new Date(), 3);
                  date.setHours(10, 0, 0, 0);
                  return toDateTimeInput(date);
                })(),
              },
              {
                label: 'Next week',
                value: (() => {
                  const date = addDays(new Date(), 7);
                  date.setHours(10, 0, 0, 0);
                  return toDateTimeInput(date);
                })(),
              },
            ].map((preset) => (
              <button
                key={preset.label}
                type="button"
                onClick={() => {
                  setDueAt(preset.value);
                  setFieldError(undefined);
                }}
                className="rounded-full border border-border bg-surface px-2.5 py-1 text-caption text-ink-secondary transition-colors hover:border-border-strong hover:bg-surface-subtle"
              >
                {preset.label}
              </button>
            ))}
          </div>
        </div>

        <Select
          label="Assigned to"
          options={owners.map((owner) => ({ value: owner.id, label: owner.name }))}
          value={assignedTo ?? ''}
          onChange={(event) => setAssignedTo(event.target.value)}
        />

        <Textarea
          label="Notes for the call"
          rows={3}
          maxLength={2000}
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
          placeholder="Confirm the demo class slot."
          hint="Visible on the lead timeline and the follow-up list."
        />
      </form>
    </Dialog>
  );
}
