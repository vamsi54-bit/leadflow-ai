import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  CircleAlert,
  MailCheck,
  Play,
  Settings2,
  Workflow,
} from 'lucide-react';
import { PageHeader } from '@/components/products/PageHeader';
import { Notice } from '@/components/products/Notice';
import { QueryError } from '@/components/products/QueryError';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Badge, type BadgeTone } from '@/components/ui/Badge';
import { Switch } from '@/components/ui/Switch';
import { Select } from '@/components/ui/Select';
import { Input } from '@/components/ui/Input';
import { Textarea } from '@/components/ui/Textarea';
import { Dialog } from '@/components/ui/Dialog';
import { EmptyState } from '@/components/ui/EmptyState';
import { SkeletonTable } from '@/components/ui/Skeleton';
import { Pagination } from '@/components/ui/Pagination';
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/Table';
import { useToast } from '@/components/ui/toast-context';
import { useAsync } from '@/hooks/useAsync';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { api, errorMessage } from '@/services';
import {
  NOTIFICATION_STATUS_LABELS,
  RUN_STATUS_LABELS,
  TEMPLATE_VARIABLES,
} from '@/config/domain';
import type { Automation, NotificationStatus, RunStatus } from '@/types/api';
import { formatDateTime, formatRelative } from '@/utils/format';

const runTone: Record<RunStatus, BadgeTone> = {
  queued: 'neutral',
  running: 'accent',
  succeeded: 'success',
  failed: 'danger',
  skipped: 'warning',
};

const notificationTone: Record<NotificationStatus, BadgeTone> = {
  queued: 'neutral',
  sent: 'success',
  failed: 'danger',
  suppressed: 'warning',
  logged: 'accent',
};

const triggerLabels: Record<Automation['trigger'], string> = {
  lead_created: 'Enquiry created',
  lead_status_changed: 'Status changed',
  follow_up_due: 'Follow-up due',
  lead_inactive: 'Lead inactive',
};

export function AutomationPage() {
  useDocumentTitle('Automation');
  const { toast } = useToast();

  const [runAutomation, setRunAutomation] = useState('');
  const [runStatus, setRunStatus] = useState('');
  const [runPage, setRunPage] = useState(1);
  const [notificationPage, setNotificationPage] = useState(1);
  const [configuring, setConfiguring] = useState<Automation | null>(null);
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [inactiveDays, setInactiveDays] = useState('7');
  const [followUpNotes, setFollowUpNotes] = useState('');
  const [configError, setConfigError] = useState<string | null>(null);
  const [configBusy, setConfigBusy] = useState(false);
  const [toggleBusy, setToggleBusy] = useState<string | null>(null);

  const automations = useAsync(() => api.automations.list(), []);
  const emailStatus = useAsync(() => api.automations.emailStatus(), []);
  const runs = useAsync(
    () =>
      api.automations.runs({
        automation_id: runAutomation || undefined,
        status: runStatus ? [runStatus] : undefined,
        page: runPage,
        page_size: 10,
      }),
    [runAutomation, runStatus, runPage],
  );
  const notifications = useAsync(
    () => api.automations.notifications({ page: notificationPage, page_size: 8 }),
    [notificationPage],
  );

  useEffect(() => {
    if (!configuring) return;
    const config = configuring.config as Record<string, unknown>;
    setSubject(typeof config.subject_template === 'string' ? config.subject_template : '');
    setBody(typeof config.body_template === 'string' ? config.body_template : '');
    setInactiveDays(
      typeof config.inactive_days === 'number' ? String(config.inactive_days) : '7',
    );
    setFollowUpNotes(
      typeof config.follow_up_notes === 'string' ? config.follow_up_notes : '',
    );
    setConfigError(null);
    setConfigBusy(false);
  }, [configuring]);

  const refreshAll = () => {
    automations.refresh();
    runs.refresh();
    notifications.refresh();
  };

  const toggle = async (automation: Automation, enabled: boolean) => {
    setToggleBusy(automation.id);
    try {
      await api.automations.update(automation.id, { is_enabled: enabled });
      toast({
        tone: 'success',
        title: enabled ? 'Workflow enabled' : 'Workflow paused',
        description: automation.name,
      });
      automations.refresh();
    } catch (error) {
      toast({ tone: 'error', title: 'Could not change workflow', description: errorMessage(error) });
      automations.refresh();
    } finally {
      setToggleBusy(null);
    }
  };

  const saveConfig = async () => {
    if (!configuring) return;
    setConfigBusy(true);
    setConfigError(null);
    try {
      const config =
        configuring.action_type === 'send_email'
          ? { subject_template: subject, body_template: body }
          : {
              inactive_days: Number(inactiveDays),
              follow_up_notes: followUpNotes,
            };
      await api.automations.update(configuring.id, { config });
      toast({ tone: 'success', title: 'Workflow updated', description: configuring.name });
      setConfiguring(null);
      refreshAll();
    } catch (error) {
      setConfigError(errorMessage(error));
    } finally {
      setConfigBusy(false);
    }
  };

  const allLogged = notifications.data?.items.every((item) => item.status === 'logged') ?? false;
  const runsTotalPages = runs.data?.total_pages ?? 0;
  const notificationsTotalPages = notifications.data?.total_pages ?? 0;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Automation"
        description="Five focused workflows. Every run is recorded, including the ones that did nothing."
      />

      <Notice
        tone="warning"
        title={
          emailStatus.data?.enabled
            ? 'Email provider configured'
            : emailStatus.data
              ? 'Email delivery is not configured'
              : 'Email status unavailable'
        }
      >
        {emailStatus.data?.enabled
          ? `Provider: ${emailStatus.data.provider}. Check delivery logs for outcomes.`
          : emailStatus.data
            ? 'Emails are recorded but not transmitted.'
            : 'Email configuration could not yet be confirmed.'}
      </Notice>

      {automations.error ? (
        <Card>
          <QueryError error={automations.error} onRetry={automations.refresh} />
        </Card>
      ) : automations.loading && !automations.data ? (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 5 }).map((_, index) => (
            <div key={index} className="h-56 rounded-lg border border-border bg-surface-subtle" />
          ))}
        </div>
      ) : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {(automations.data ?? []).map((automation) => (
            <Card key={automation.id} className="flex flex-col">
              <CardBody className="flex flex-1 flex-col">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex min-w-0 items-start gap-2.5">
                    <span className="flex size-8 shrink-0 items-center justify-center rounded-md border border-border bg-surface-subtle text-ink-secondary">
                      <Workflow className="size-4" strokeWidth={1.75} aria-hidden />
                    </span>
                    <div className="min-w-0">
                      <h2 className="text-h3 text-ink">{automation.name}</h2>
                      <p className="mt-0.5 text-caption text-ink-tertiary">
                        {triggerLabels[automation.trigger]}
                      </p>
                    </div>
                  </div>
                  <Switch
                    checked={automation.is_enabled}
                    onCheckedChange={(checked) => void toggle(automation, checked)}
                    label={<span className="sr-only">Enable {automation.name}</span>}
                    disabled={toggleBusy === automation.id}
                    className="shrink-0"
                  />
                </div>

                <p className="mt-3 flex-1 text-small text-ink-secondary">{automation.description}</p>

                <div className="mt-3 flex flex-wrap items-center gap-1.5">
                  <Badge tone={automation.is_enabled ? 'success' : 'neutral'} dot>
                    {automation.is_enabled ? 'Enabled' : 'Paused'}
                  </Badge>
                  <Badge tone="neutral">
                    {automation.action_type === 'send_email' ? 'Sends email' : 'Creates follow-up'}
                  </Badge>
                </div>

                <dl className="mt-3 grid grid-cols-3 gap-2 border-t border-border pt-3 text-center">
                  {[
                    ['Succeeded', automation.runs_last_24h.succeeded],
                    ['Failed', automation.runs_last_24h.failed],
                    ['Skipped', automation.runs_last_24h.skipped],
                  ].map(([label, value]) => (
                    <div key={label}>
                      <dt className="text-caption text-ink-tertiary">{label}</dt>
                      <dd className="text-small font-medium text-ink tabular">{value}</dd>
                    </div>
                  ))}
                </dl>

                <div className="mt-3 flex items-center justify-between gap-2 border-t border-border pt-3">
                  <p className="flex items-center gap-1.5 text-caption text-ink-tertiary">
                    <Play className="size-3" strokeWidth={1.75} aria-hidden />
                    {automation.last_run
                      ? `Last run ${formatRelative(automation.last_run.at)}`
                      : 'No runs yet'}
                  </p>
                  <div className="flex items-center gap-1">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => {
                        setRunAutomation(automation.id);
                        setRunPage(1);
                      }}
                    >
                      Runs
                    </Button>
                    <Button variant="secondary" size="sm" onClick={() => setConfiguring(automation)}>
                      <Settings2 className="size-3.5" strokeWidth={1.75} aria-hidden />
                      Configure
                    </Button>
                  </div>
                </div>
              </CardBody>
            </Card>
          ))}
        </div>
      )}

      <Card>
        <CardHeader
          title="Run history"
          description="Each attempt, the lead it touched, and why it was skipped or failed."
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <Select
                aria-label="Filter runs by workflow"
                className="w-full sm:w-auto"
                options={[
                  { value: '', label: 'All workflows' },
                  ...(automations.data ?? []).map((item) => ({
                    value: item.id,
                    label: item.name,
                  })),
                ]}
                value={runAutomation}
                onChange={(event) => {
                  setRunAutomation(event.target.value);
                  setRunPage(1);
                }}
              />
              <Select
                aria-label="Filter runs by status"
                className="w-full sm:w-auto"
                options={[
                  { value: '', label: 'Any status' },
                  ...(Object.keys(RUN_STATUS_LABELS) as RunStatus[]).map((status) => ({
                    value: status,
                    label: RUN_STATUS_LABELS[status],
                  })),
                ]}
                value={runStatus}
                onChange={(event) => {
                  setRunStatus(event.target.value);
                  setRunPage(1);
                }}
              />
            </div>
          }
        />
        {runs.loading && !runs.data ? (
          <SkeletonTable rows={6} />
        ) : runs.error ? (
          <QueryError error={runs.error} onRetry={runs.refresh} />
        ) : (runs.data?.items.length ?? 0) === 0 ? (
          <EmptyState
            icon={<Workflow />}
            title="No matching runs"
            description="Change the workflow or status filter to see recorded runs."
          />
        ) : (
          <>
            <div className="hidden md:block">
              <Table>
                <THead>
                  <TR>
                    <TH>Started</TH>
                    <TH>Workflow</TH>
                    <TH>Lead</TH>
                    <TH>Status</TH>
                    <TH>Details</TH>
                  </TR>
                </THead>
                <TBody>
                  {(runs.data?.items ?? []).map((run) => (
                    <TR key={run.id}>
                      <TD className="whitespace-nowrap">{formatDateTime(run.started_at)}</TD>
                      <TD>
                        <span className="font-medium text-ink">{run.automation_name}</span>
                        <p className="text-caption text-ink-tertiary">{triggerLabels[run.trigger]}</p>
                      </TD>
                      <TD>
                        {run.lead_id ? (
                          <Link
                            to={`/app/leads/${run.lead_id}`}
                            className="hover:text-accent-700"
                          >
                            {run.lead_name}
                          </Link>
                        ) : (
                          '—'
                        )}
                      </TD>
                      <TD>
                        <Badge tone={runTone[run.status]}>{RUN_STATUS_LABELS[run.status]}</Badge>
                      </TD>
                      <TD>
                        <span className="line-clamp-2 max-w-[280px] text-caption text-ink-tertiary">
                          {run.error_message ??
                            (run.skip_reason
                              ? `Skipped: ${run.skip_reason.replace(/_/g, ' ')}`
                              : run.status === 'succeeded'
                                ? 'Completed without error'
                                : '—')}
                        </span>
                      </TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            </div>
            <ul className="divide-y divide-border md:hidden">
              {(runs.data?.items ?? []).map((run) => (
                <li key={run.id} className="p-4">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate text-small font-medium text-ink">{run.automation_name}</p>
                      <p className="text-caption text-ink-tertiary">
                        {formatDateTime(run.started_at)} · {triggerLabels[run.trigger]}
                      </p>
                    </div>
                    <Badge tone={runTone[run.status]}>{RUN_STATUS_LABELS[run.status]}</Badge>
                  </div>
                  <p className="mt-1.5 text-caption text-ink-tertiary">
                    {run.lead_id ? (
                      <Link to={`/app/leads/${run.lead_id}`} className="text-accent-600">
                        {run.lead_name}
                      </Link>
                    ) : (
                      'No lead'
                    )}
                    {run.error_message
                      ? ` · ${run.error_message}`
                      : run.skip_reason
                        ? ` · skipped: ${run.skip_reason.replace(/_/g, ' ')}`
                        : ''}
                  </p>
                </li>
              ))}
            </ul>
            <div className="border-t border-border px-4 py-3">
              <Pagination
                page={runs.data?.page ?? 1}
                totalPages={runsTotalPages}
                onPageChange={setRunPage}
              />
            </div>
          </>
        )}
      </Card>

      <Card>
        <CardHeader
          title="Delivery log"
          description="What was sent, recorded, suppressed or failed."
          actions={
            <Link
              to="/app/leads"
              className="inline-flex items-center gap-1 text-small font-medium text-accent-600 hover:text-accent-700"
            >
              Leads
              <ArrowRight className="size-3.5" strokeWidth={2} aria-hidden />
            </Link>
          }
        />
        {notifications.loading && !notifications.data ? (
          <SkeletonTable rows={5} />
        ) : notifications.error ? (
          <QueryError error={notifications.error} onRetry={notifications.refresh} />
        ) : (notifications.data?.items.length ?? 0) === 0 ? (
          <EmptyState
            icon={<MailCheck />}
            title="No delivery records"
            description="When an email workflow runs, its delivery attempt appears here."
          />
        ) : (
          <>
            <div className="hidden md:block">
              <Table>
                <THead>
                  <TR>
                    <TH>Created</TH>
                    <TH>Recipient</TH>
                    <TH>Subject</TH>
                    <TH>Status</TH>
                  </TR>
                </THead>
                <TBody>
                  {(notifications.data?.items ?? []).map((item) => (
                    <TR key={item.id}>
                      <TD className="whitespace-nowrap">{formatDateTime(item.created_at)}</TD>
                      <TD>{item.recipient}</TD>
                      <TD>
                        <span className="line-clamp-1 max-w-[320px]">{item.subject}</span>
                      </TD>
                      <TD>
                        <Badge tone={notificationTone[item.status]}>
                          {NOTIFICATION_STATUS_LABELS[item.status]}
                        </Badge>
                      </TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            </div>
            <ul className="divide-y divide-border md:hidden">
              {(notifications.data?.items ?? []).map((item) => (
                <li key={item.id} className="p-4">
                  <div className="flex items-start justify-between gap-2">
                    <p className="min-w-0 truncate text-small font-medium text-ink">{item.subject}</p>
                    <Badge tone={notificationTone[item.status]}>
                      {NOTIFICATION_STATUS_LABELS[item.status]}
                    </Badge>
                  </div>
                  <p className="mt-1 truncate text-caption text-ink-tertiary">
                    {item.recipient} · {formatDateTime(item.created_at)}
                  </p>
                </li>
              ))}
            </ul>
            <div className="border-t border-border px-4 py-3">
              <Pagination
                page={notifications.data?.page ?? 1}
                totalPages={notificationsTotalPages}
                onPageChange={setNotificationPage}
              />
            </div>
          </>
        )}
        <div className="border-t border-border bg-surface-subtle px-4 py-3">
          <p className="text-caption font-medium tracking-[0.08em] text-ink-tertiary uppercase">
            Status legend
          </p>
          <dl className="mt-2 grid gap-1.5 text-caption sm:grid-cols-2">
            <div className="flex gap-1.5">
              <dt className="font-medium text-accent-700">Recorded only</dt>
              <dd className="text-ink-tertiary">
                Stored in the log. No email was sent because no provider is configured.
              </dd>
            </div>
            <div className="flex gap-1.5">
              <dt className="font-medium text-success-700">Sent</dt>
              <dd className="text-ink-tertiary">The provider accepted the message.</dd>
            </div>
            <div className="flex gap-1.5">
              <dt className="font-medium text-danger-700">Failed</dt>
              <dd className="text-ink-tertiary">The provider rejected or timed out.</dd>
            </div>
            <div className="flex gap-1.5">
              <dt className="font-medium text-ink-secondary">Suppressed / queued</dt>
              <dd className="text-ink-tertiary">
                Not attempted by policy, or waiting for a worker.
              </dd>
            </div>
          </dl>
          {allLogged ? (
            <p className="mt-2 flex items-start gap-1.5 text-caption text-ink-tertiary">
              <CircleAlert className="mt-0.5 size-3 shrink-0" strokeWidth={1.75} aria-hidden />
              Every message shown here was recorded only, not transmitted. The interface never
              claims a delivery that did not happen.
            </p>
          ) : null}
        </div>
      </Card>

      <Dialog
        open={Boolean(configuring)}
        onClose={() => setConfiguring(null)}
        size="lg"
        title={configuring ? `Configure: ${configuring.name}` : 'Configure workflow'}
        description="Templates only accept the variables listed below. Unknown variables are rejected."
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfiguring(null)} disabled={configBusy}>
              Cancel
            </Button>
            <Button onClick={() => void saveConfig()} loading={configBusy}>
              Save workflow
            </Button>
          </>
        }
      >
        {configError ? (
          <p
            className="mb-3 rounded-md border border-danger-100 bg-danger-50 px-3 py-2 text-small text-danger-700"
            role="alert"
          >
            {configError}
          </p>
        ) : null}

        {configuring?.action_type === 'send_email' ? (
          <div className="space-y-3">
            <Input
              label="Subject template"
              value={subject}
              onChange={(event) => setSubject(event.target.value)}
            />
            <Textarea
              label="Body template"
              rows={5}
              value={body}
              onChange={(event) => setBody(event.target.value)}
            />
            <div className="rounded-md border border-border bg-surface-subtle px-3 py-2">
              <p className="text-caption font-medium text-ink-secondary">Allowed variables</p>
              <p className="mt-1 flex flex-wrap gap-1.5">
                {TEMPLATE_VARIABLES.map((variable) => (
                  <code
                    key={variable}
                    className="rounded-sm border border-border bg-surface px-1.5 py-0.5 text-caption text-ink"
                  >
                    {`{{${variable}}}`}
                  </code>
                ))}
              </p>
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            <Input
              label="Inactive after (days)"
              type="number"
              min={1}
              max={60}
              value={inactiveDays}
              onChange={(event) => setInactiveDays(event.target.value)}
              hint="A whole number from 1 to 60. The backend rejects anything else."
            />
            <Textarea
              label="Follow-up note template"
              rows={3}
              value={followUpNotes}
              onChange={(event) => setFollowUpNotes(event.target.value)}
              hint="You can use {{inactive_days}} and {{lead_name}}."
            />
          </div>
        )}
      </Dialog>
    </div>
  );
}