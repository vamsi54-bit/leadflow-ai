import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Building2,
  CheckCircle2,
  ClipboardCopy,
  ExternalLink,
  LogOut,
  RotateCcw,
  ShieldCheck,
  UserRound,
} from 'lucide-react';
import { PageHeader } from '@/components/products/PageHeader';
import { Notice } from '@/components/products/Notice';
import { QueryError } from '@/components/products/QueryError';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Select } from '@/components/ui/Select';
import { Dialog } from '@/components/ui/Dialog';
import { Skeleton } from '@/components/ui/Skeleton';
import { useToast } from '@/components/ui/toast-context';
import { useAsync } from '@/hooks/useAsync';
import { useAuth } from '@/auth/auth-context';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { api, errorMessage, usingMocks } from '@/services';
import { formatDateTime } from '@/utils/format';
import { copyText } from '@/utils/clipboard';

const TIMEZONES = [
  { value: 'Asia/Kolkata', label: 'Asia/Kolkata (IST)' },
  { value: 'Asia/Dubai', label: 'Asia/Dubai (GST)' },
  { value: 'Asia/Singapore', label: 'Asia/Singapore (SGT)' },
  { value: 'Europe/London', label: 'Europe/London' },
  { value: 'America/New_York', label: 'America/New_York' },
  { value: 'Australia/Sydney', label: 'Australia/Sydney' },
  { value: 'UTC', label: 'UTC' },
];

export function SettingsPage() {
  useDocumentTitle('Settings');
  const { user, logout, refresh } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();

  const organization = useAsync(() => api.organization.get(), []);
  const [name, setName] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [timezone, setTimezone] = useState('Asia/Kolkata');
  const [notifyEmail, setNotifyEmail] = useState('');
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);
  const [resetBusy, setResetBusy] = useState(false);
  const [signOutBusy, setSignOutBusy] = useState(false);

  useEffect(() => {
    if (!organization.data) return;
    setName(organization.data.name);
    setDisplayName(organization.data.display_name);
    setTimezone(organization.data.timezone);
    setNotifyEmail(organization.data.notify_email ?? '');
  }, [organization.data]);

  const saveOrganization = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setSaveError(null);
    try {
      await api.organization.update({
        name: name.trim(),
        display_name: displayName.trim(),
        timezone,
        notify_email: notifyEmail.trim() || null,
      });
      await refresh();
      organization.refresh();
      toast({ tone: 'success', title: 'Workspace updated' });
    } catch (error) {
      setSaveError(errorMessage(error));
    } finally {
      setSaving(false);
    }
  };

  const copyLink = async () => {
    if (!organization.data) return;
    if (await copyText(organization.data.public_form_url)) {
      setCopied(true);
      toast({ tone: 'success', title: 'Public form link copied' });
      window.setTimeout(() => setCopied(false), 2500);
    } else {
      toast({
        tone: 'error',
        title: 'Could not copy the link',
        description: 'Select the address and copy it manually.',
      });
    }
  };

  const resetDemo = async () => {
    setResetBusy(true);
    try {
      const result = await api.demo.reset();
      toast({
        tone: 'success',
        title: 'Demo data cleared',
        description: `${result.leads} leads, ${result.follow_ups} follow-ups and ${result.activities} activity entries deleted.`,
      });
      setResetOpen(false);
      organization.refresh();
      navigate('/app');
    } catch (error) {
      toast({ tone: 'error', title: 'Could not reset demo', description: errorMessage(error) });
    } finally {
      setResetBusy(false);
    }
  };

  const signOut = async () => {
    setSignOutBusy(true);
    try {
      await logout();
      navigate('/login', { replace: true });
    } finally {
      setSignOutBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="Settings"
        description="The workspace profile, the public enquiry link and workspace controls."
      />

      {organization.error ? (
        <Card>
          <QueryError error={organization.error} onRetry={organization.refresh} />
        </Card>
      ) : organization.loading && !organization.data ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <Skeleton className="h-64 w-full rounded-lg" />
          <Skeleton className="h-64 w-full rounded-lg" />
        </div>
      ) : organization.data ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="space-y-4">
            <Card>
              <CardHeader
                title="Your profile"
                description="The person signed in to this browser session."
                actions={<UserRound className="size-4 text-ink-tertiary" strokeWidth={1.75} aria-hidden />}
              />
              <CardBody>
                <div className="flex items-center gap-3">
                  <span className="flex size-11 items-center justify-center rounded-full bg-surface-sunken text-small font-medium text-ink-secondary">
                    {user?.name
                      .split(/\s+/)
                      .slice(0, 2)
                      .map((part) => part[0])
                      .join('') ?? 'DO'}
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-h3 text-ink">{user?.name}</p>
                    <p className="truncate text-small text-ink-tertiary">{user?.email}</p>
                  </div>
                  <span className="ml-auto rounded-full border border-border bg-surface-subtle px-2 py-0.5 text-caption capitalize text-ink-secondary">
                    {user?.role}
                  </span>
                </div>
                <dl className="mt-5 space-y-2 border-t border-border pt-4 text-small">
                  <div className="flex justify-between gap-3">
                    <dt className="text-ink-tertiary">Workspace</dt>
                    <dd className="text-ink">{user?.organization.display_name}</dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-ink-tertiary">Timezone</dt>
                    <dd className="text-ink">{user?.organization.timezone}</dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-ink-tertiary">Last sign-in</dt>
                    <dd className="text-ink">
                      {user?.last_login_at ? formatDateTime(user.last_login_at) : 'This session'}
                    </dd>
                  </div>
                </dl>
                <Button
                  variant="secondary"
                  className="mt-4 w-full"
                  onClick={() => void signOut()}
                  loading={signOutBusy}
                >
                  <LogOut className="size-3.5" strokeWidth={1.75} aria-hidden />
                  Sign out
                </Button>
              </CardBody>
            </Card>

            <Card>
              <CardHeader
                title="Public enquiry form"
                description="Share this address on the institute website or in WhatsApp replies."
                actions={<Building2 className="size-4 text-ink-tertiary" strokeWidth={1.75} aria-hidden />}
              />
              <CardBody className="space-y-3">
                <div className="flex items-center gap-2 rounded-md border border-border bg-surface-subtle px-3 py-2">
                  <code className="min-w-0 flex-1 truncate text-caption text-ink">
                    {organization.data.public_form_url}
                  </code>
                  <Button variant="secondary" size="sm" onClick={() => void copyLink()}>
                    {copied ? (
                      <CheckCircle2 className="size-3.5 text-success-600" strokeWidth={2} aria-hidden />
                    ) : (
                      <ClipboardCopy className="size-3.5" strokeWidth={1.75} aria-hidden />
                    )}
                    {copied ? 'Copied' : 'Copy'}
                  </Button>
                </div>
                <div className="flex flex-wrap gap-2">
                  <a
                    href={organization.data.public_form_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex h-8 items-center gap-1.5 rounded-md border border-border-strong bg-surface px-3 text-small font-medium text-ink shadow-xs transition-colors hover:bg-surface-subtle"
                  >
                    <ExternalLink className="size-3.5" strokeWidth={1.75} aria-hidden />
                    Open form
                  </a>
                  <span className="self-center text-caption text-ink-tertiary">
                    Form key: <code>{organization.data.public_form_key}</code>
                  </span>
                </div>
                <p className="text-caption text-ink-tertiary">
                  New enquiries appear in the lead list with the source “Website form”. A repeat
                  email or phone number is added to the existing lead instead of creating a
                  duplicate.
                </p>
              </CardBody>
            </Card>
          </div>

          <div className="space-y-4">
            <Card>
              <CardHeader
                title="Organisation"
                description="Used in the interface, notification email and timezone-based follow-up buckets."
              />
              <CardBody>
                <form onSubmit={saveOrganization} className="space-y-3">
                  {saveError ? (
                    <p
                      className="rounded-md border border-danger-100 bg-danger-50 px-3 py-2 text-small text-danger-700"
                      role="alert"
                    >
                      {saveError}
                    </p>
                  ) : null}
                  <Input
                    label="Legal or account name"
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                    required
                  />
                  <Input
                    label="Display name"
                    value={displayName}
                    onChange={(event) => setDisplayName(event.target.value)}
                    required
                    hint="Shown on the public enquiry form."
                  />
                  <Select
                    label="Timezone"
                    options={TIMEZONES}
                    value={timezone}
                    onChange={(event) => setTimezone(event.target.value)}
                    hint="Overdue and due-today follow-ups use the start and end of this local day."
                  />
                  <Input
                    label="Notification email"
                    type="email"
                    value={notifyEmail}
                    onChange={(event) => setNotifyEmail(event.target.value)}
                    hint="Where owner alerts would be sent. Email delivery is not connected in this build."
                  />
                  <Button type="submit" loading={saving} className="w-full">
                    Save changes
                  </Button>
                </form>
              </CardBody>
            </Card>

            <Card>
              <CardHeader
                title="Build information"
                description="What is actually running behind this interface."
                actions={<ShieldCheck className="size-4 text-ink-tertiary" strokeWidth={1.75} aria-hidden />}
              />
              <CardBody>
                <dl className="space-y-2 text-small">
                  <div className="flex justify-between gap-3">
                    <dt className="text-ink-tertiary">Data adapter</dt>
                    <dd className="font-medium text-ink">
                      {usingMocks ? 'Typed local mock' : 'HTTP API'}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-ink-tertiary">Workspace kind</dt>
                    <dd className="text-ink">
                      {organization.data.is_demo ? 'Demo workspace' : 'Standard workspace'}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-ink-tertiary">Email delivery</dt>
                    <dd className="text-ink">Not configured</dd>
                  </div>
                </dl>
                {usingMocks ? (
                  <p className="mt-3 text-caption text-ink-tertiary">
                    Changes live in memory for this browser tab. Reloading the page restores the
                    seed data.
                  </p>
                ) : null}
              </CardBody>
            </Card>

            {organization.data.is_demo ? (
              <Card>
                <CardHeader
                  title="Demo data"
                  description="Permanently clear the records in this demo workspace."
                  actions={<RotateCcw className="size-4 text-ink-tertiary" strokeWidth={1.75} aria-hidden />}
                />
                <CardBody>
                  <p className="text-small text-ink-secondary">
                    This deletes every lead, note, follow-up, activity entry, automation run and
                    notification in this demo workspace. It does not reseed sample records.
                  </p>
                  <Button variant="danger" className="mt-3" onClick={() => setResetOpen(true)}>
                    <RotateCcw className="size-3.5" strokeWidth={1.75} aria-hidden />
                    Reset demo data
                  </Button>
                </CardBody>
              </Card>
            ) : null}
          </div>
        </div>
      ) : null}

      <Dialog
        open={resetOpen}
        onClose={() => setResetOpen(false)}
        title="Clear the demo workspace?"
        description="Every lead and all related records will be deleted. This cannot be undone."
        footer={
          <>
            <Button variant="ghost" onClick={() => setResetOpen(false)} disabled={resetBusy}>
              Cancel
            </Button>
            <Button variant="danger" onClick={() => void resetDemo()} loading={resetBusy}>
              Reset demo data
            </Button>
          </>
        }
      >
        <Notice tone="warning" title="This cannot be undone">
          The reset deletes leads, notes, follow-ups, activity, automation runs and notifications.
          The workspace profile and automation settings are kept. Sample records are not recreated.
        </Notice>
      </Dialog>
    </div>
  );
}
