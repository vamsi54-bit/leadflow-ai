import {
  CalendarClock,
  Check,
  ChevronDown,
  Mail,
  MoreHorizontal,
  Pencil,
  Plus,
  Search,
  SlidersHorizontal,
  Trash2,
  Users,
} from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { Badge, PriorityBadge, StatusBadge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardFooter, CardHeader } from '@/components/ui/Card';
import { Checkbox } from '@/components/ui/Checkbox';
import { Dialog } from '@/components/ui/Dialog';
import { DropdownMenu } from '@/components/ui/DropdownMenu';
import { EmptyState } from '@/components/ui/EmptyState';
import { ErrorState } from '@/components/ui/ErrorState';
import { Input } from '@/components/ui/Input';
import { MetricCard } from '@/components/ui/MetricCard';
import { Pagination } from '@/components/ui/Pagination';
import { Popover } from '@/components/ui/Popover';
import { Select } from '@/components/ui/Select';
import { Skeleton, SkeletonTable, SkeletonText } from '@/components/ui/Skeleton';
import { Spinner } from '@/components/ui/Spinner';
import { Switch } from '@/components/ui/Switch';
import { TBody, TD, TH, THead, TR, Table } from '@/components/ui/Table';
import { Textarea } from '@/components/ui/Textarea';
import { useToast } from '@/components/ui/toast-context';
import { Tooltip } from '@/components/ui/Tooltip';

function Section({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <section className="scroll-mt-20">
      <div className="mb-3">
        <h2 className="text-h2 text-ink">{title}</h2>
        <p className="mt-0.5 max-w-2xl text-small text-ink-tertiary">{description}</p>
      </div>
      {children}
    </section>
  );
}

function Row({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={`flex flex-wrap items-center gap-3 ${className ?? ''}`}>{children}</div>;
}

export function ComponentGallery() {
  const { toast } = useToast();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [switchOn, setSwitchOn] = useState(true);
  const [checked, setChecked] = useState(false);
  const [page, setPage] = useState(2);
  const [sort, setSort] = useState<'asc' | 'desc' | null>('asc');

  return (
    <div className="space-y-10 pb-16">
      <header>
        <p className="text-caption font-medium tracking-[0.08em] text-accent-600 uppercase">
          Development only
        </p>
        <h1 className="mt-1 text-h1 text-ink">Component gallery</h1>
        <p className="mt-1 max-w-2xl text-body text-ink-secondary">
          Every primitive in every state, rendered on the real token set. Sample values are
          illustrative — they are not product data.
        </p>
      </header>

      <Section
        title="Buttons"
        description="Five variants, three sizes, plus loading, disabled and icon-only states. One primary action per view."
      >
        <Card>
          <CardBody className="space-y-5">
            <Row>
              <Button>Add lead</Button>
              <Button variant="secondary">Export</Button>
              <Button variant="ghost">Cancel</Button>
              <Button variant="danger">Delete lead</Button>
              <Button variant="link">View all</Button>
            </Row>
            <Row>
              <Button size="sm">Small</Button>
              <Button size="md">Medium</Button>
              <Button size="lg">Large</Button>
            </Row>
            <Row>
              <Button loading>Save changes</Button>
              <Button variant="secondary" disabled>
                Disabled
              </Button>
              <Button variant="secondary" size="sm" iconOnly aria-label="Search">
                <Search className="size-4" strokeWidth={1.75} aria-hidden />
              </Button>
              <Button size="sm" iconOnly aria-label="Add lead">
                <Plus className="size-4" strokeWidth={1.75} aria-hidden />
              </Button>
              <Button variant="ghost" size="sm" iconOnly aria-label="More actions">
                <MoreHorizontal className="size-4" strokeWidth={1.75} aria-hidden />
              </Button>
            </Row>
          </CardBody>
        </Card>
      </Section>

      <Section
        title="Status and badges"
        description="Colour is always redundant: every badge carries a text label. Urgent uses a filled dot; lost does not."
      >
        <Card>
          <CardBody className="space-y-5">
            <Row>
              <StatusBadge status="new" />
              <StatusBadge status="contacted" />
              <StatusBadge status="qualified" />
              <StatusBadge status="converted" />
              <StatusBadge status="lost" />
              <StatusBadge status="archived" />
            </Row>
            <Row>
              <PriorityBadge priority="low" />
              <PriorityBadge priority="medium" />
              <PriorityBadge priority="high" />
              <PriorityBadge priority="urgent" />
            </Row>
            <Row>
              <Badge tone="accent">Accent</Badge>
              <Badge tone="neutral">Neutral</Badge>
              <Badge tone="success" dot>
                Delivered
              </Badge>
              <Badge tone="warning" dot>
                Due today
              </Badge>
              <Badge tone="danger" dot>
                Overdue
              </Badge>
            </Row>
          </CardBody>
        </Card>
      </Section>

      <Section
        title="Form controls"
        description="Labels above controls, helper text replaced by the error message, and every error programmatically associated."
      >
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardBody className="space-y-4">
              <Input label="Full name" placeholder="e.g. Ananya Rao" required />
              <Input
                label="Email"
                type="email"
                defaultValue="ananya@"
                error="Enter a complete email address, including the domain."
              />
              <Input label="Phone" hint="Include the country code." defaultValue="+91 " />
              <Select
                label="Lead source"
                placeholder="Select a source"
                options={[
                  { value: 'website', label: 'Website' },
                  { value: 'walk_in', label: 'Walk-in' },
                  { value: 'referral', label: 'Referral' },
                  { value: 'social', label: 'Social media' },
                ]}
              />
              <Textarea label="Note" placeholder="What was discussed?" />
            </CardBody>
          </Card>
          <Card>
            <CardBody className="space-y-5">
              <Checkbox
                label="Send an acknowledgement email"
                description="Recorded in the activity log even when no provider is configured."
                checked={checked}
                onChange={(event) => setChecked(event.target.checked)}
              />
              <Checkbox label="Disabled option" disabled />
              <div className="h-px bg-border" />
              <Switch
                label="Follow-up reminders"
                description="Create a reminder 24 hours before a follow-up is due."
                checked={switchOn}
                onCheckedChange={setSwitchOn}
              />
              <div className="h-px bg-border" />
              <div className="flex items-center gap-2">
                <Spinner />
                <span className="text-small text-ink-tertiary">Loading state for inline use</span>
              </div>
            </CardBody>
          </Card>
        </div>
      </Section>

      <Section
        title="Metric cards"
        description="Label, value, then context. No sparkline unless real series data is supplied."
      >
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard label="Total leads" value="248" delta={{ value: '+12', label: 'last 30 days', direction: 'up' }} emphasis />
          <MetricCard label="Follow-ups due" value="42" hint="Today and overdue" />
          <MetricCard label="Conversion rate" value="27.0%" delta={{ value: '+2.4 pts', label: 'vs last month', direction: 'up' }} />
          <MetricCard label="Lost this month" value="18" delta={{ value: '−3', label: 'vs last month', direction: 'down' }} />
        </div>
      </Section>

      <Section
        title="Table"
        description="44 px rows, sortable headers, numeric columns right-aligned with tabular figures, row actions on hover and focus."
      >
        <Card className="overflow-hidden">
          <CardHeader
            title="Recent leads"
            description="Sample rows"
            actions={
              <Button size="sm" variant="secondary">
                <Plus className="size-4" strokeWidth={1.75} aria-hidden />
                Add lead
              </Button>
            }
          />
          <Table>
            <THead>
              <TR>
                <TH className="w-10">
                  <span className="sr-only">Select</span>
                </TH>
                <TH>Name</TH>
                <TH>Source</TH>
                <TH>Status</TH>
                <TH
                  sortable
                  sortDirection={sort}
                  onSort={() => setSort((value) => (value === 'asc' ? 'desc' : 'asc'))}
                  align="right"
                >
                  Days open
                </TH>
                <TH className="w-10">
                  <span className="sr-only">Actions</span>
                </TH>
              </TR>
            </THead>
            <TBody>
              {[
                { name: 'Ananya Rao', email: 'ananya@example.com', source: 'Website', status: 'new' as const, days: 1 },
                { name: 'Vikram Shah', email: 'vikram@example.com', source: 'Referral', status: 'qualified' as const, days: 6 },
                { name: 'Meera Nair', email: 'meera@example.com', source: 'Walk-in', status: 'contacted' as const, days: 3 },
                { name: 'Rahul Verma', email: 'rahul@example.com', source: 'Social media', status: 'lost' as const, days: 21 },
              ].map((lead, index) => (
                <TR key={lead.email} interactive={index !== 1} selected={index === 1}>
                  <TD>
                    <Checkbox label={<span className="sr-only">Select {lead.name}</span>} defaultChecked={index === 1} />
                  </TD>
                  <TD>
                    <span className="block font-medium text-ink">{lead.name}</span>
                    <span className="block truncate text-caption text-ink-tertiary">
                      {lead.email}
                    </span>
                  </TD>
                  <TD>{lead.source}</TD>
                  <TD>
                    <StatusBadge status={lead.status} />
                  </TD>
                  <TD align="right">{lead.days}</TD>
                  <TD>
                    <DropdownMenu
                      label={`Actions for ${lead.name}`}
                      trigger={
                        <span className="inline-flex size-8 items-center justify-center rounded-md text-ink-tertiary hover:bg-surface-sunken hover:text-ink">
                          <MoreHorizontal className="size-4" strokeWidth={1.75} aria-hidden />
                        </span>
                      }
                      items={[
                        {
                          label: 'Edit lead',
                          icon: <Pencil />,
                          onSelect: () => toast({ title: 'Sample action', description: 'Edit opened.' }),
                        },
                        {
                          label: 'Log a message',
                          icon: <Mail />,
                          onSelect: () => toast({ title: 'Sample action', description: 'Message logged.' }),
                        },
                        { type: 'separator' as const },
                        {
                          label: 'Delete lead',
                          icon: <Trash2 />,
                          destructive: true,
                          onSelect: () => toast({ tone: 'error', title: 'Sample action', description: 'Delete would open a confirmation.' }),
                        },
                      ]}
                    />
                  </TD>
                </TR>
              ))}
            </TBody>
          </Table>
          <div className="border-t border-border px-4 py-3">
            <Pagination page={page} totalPages={9} onPageChange={setPage} />
          </div>
        </Card>
      </Section>

      <Section
        title="Overlays and feedback"
        description="Dialog, dropdown, tooltip and toasts. Focus is trapped in dialogs, restored on close, and Escape always works."
      >
        <Card>
          <CardBody className="space-y-5">
            <Row>
              <Button variant="secondary" onClick={() => setDialogOpen(true)}>
                Open dialog
              </Button>
              <DropdownMenu
                label="Example actions"
                trigger={
                  <span className="inline-flex h-9 items-center gap-1.5 rounded-md border border-border-strong bg-surface px-3 text-body text-ink shadow-xs">
                    Actions
                    <ChevronDown className="size-4 text-ink-tertiary" strokeWidth={1.75} aria-hidden />
                  </span>
                }
                items={[
                  { label: 'Mark as contacted', icon: <Check />, onSelect: () => toast({ title: 'Marked as contacted' }) },
                  { label: 'Schedule follow-up', icon: <CalendarClock />, onSelect: () => toast({ title: 'Follow-up scheduled' }) },
                  { type: 'separator' as const },
                  { label: 'Archive lead', icon: <Users />, onSelect: () => toast({ title: 'Lead archived' }) },
                ]}
              />
              <Tooltip content="Tooltips explain icon-only controls." side="top">
                <Button variant="ghost" size="sm" iconOnly aria-label="Search leads">
                  <Search className="size-4" strokeWidth={1.75} aria-hidden />
                </Button>
              </Tooltip>
              <Popover
                label="Filter leads"
                triggerLabel="Filters"
                triggerIcon={<SlidersHorizontal className="size-4" strokeWidth={1.75} aria-hidden />}
                align="start"
              >
                <div className="space-y-3">
                  <p className="text-label font-medium text-ink">Status</p>
                  <Checkbox label="New" defaultChecked />
                  <Checkbox label="Qualified" />
                  <Checkbox label="Overdue follow-up" />
                  <Button size="sm" className="w-full" onClick={() => toast({ title: 'Filters applied' })}>
                    Apply filters
                  </Button>
                </div>
              </Popover>
            </Row>
            <Row>
              <Button variant="secondary" onClick={() => toast({ title: 'Saved', description: 'Changes were recorded.' })}>
                Success toast
              </Button>
              <Button variant="secondary" onClick={() => toast({ tone: 'error', title: 'Could not save', description: 'The server rejected the request.' })}>
                Error toast
              </Button>
              <Button variant="secondary" onClick={() => toast({ tone: 'info', title: 'Recorded only', description: 'Email provider not configured.' })}>
                Info toast
              </Button>
            </Row>
          </CardBody>
          <CardFooter>
            <Button variant="ghost" size="sm">
              Reset
            </Button>
            <Button size="sm" onClick={() => toast({ title: 'Sample saved' })}>
              Save changes
            </Button>
          </CardFooter>
        </Card>
      </Section>

      <Section
        title="Loading, empty and error"
        description="Skeletons mirror the real layout. Empty and error states are distinct and both offer a next action."
      >
        <div className="grid gap-4 lg:grid-cols-3">
          <Card>
            <CardHeader title="Skeleton" />
            <CardBody className="space-y-4">
              <SkeletonText lines={3} />
              <Skeleton className="h-9 w-32" />
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="Table skeleton" />
            <SkeletonTable rows={3} />
          </Card>
          <Card>
            <CardHeader title="Spinner in context" />
            <CardBody>
              <SkeletonText lines={1} className="mb-3" />
              <Spinner label="Loading leads" />
            </CardBody>
          </Card>
        </div>
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <Card>
            <EmptyState
              icon={<CalendarClock />}
              title="No follow-ups due today."
              description="Scheduled follow-ups will appear here on the day they are due."
            />
          </Card>
          <Card>
            <ErrorState
              title="Could not load leads"
              message="The request timed out. Check the connection and try again."
              requestId="req_01HQ8X4T2M"
              onRetry={() => toast({ title: 'Retry requested' })}
            />
          </Card>
        </div>
      </Section>

      <Section
        title="Type scale"
        description="Inter Variable, weights 400–600 only. Headings use sentence case and negative tracking."
      >
        <Card>
          <CardBody className="space-y-3">
            <p className="text-display text-ink">Display 30/36</p>
            <p className="text-h1 text-ink">Heading one 24/32</p>
            <p className="text-h2 text-ink">Heading two 18/26</p>
            <p className="text-h3 text-ink">Heading three 15/22</p>
            <p className="text-body text-ink">
              Body 14/22 — the default for descriptions, forms and table-adjacent content.
            </p>
            <p className="text-small text-ink-secondary">
              Small 13/20 — table cells and secondary metadata.
            </p>
            <p className="text-label font-medium text-ink">Label 13/18</p>
            <p className="text-caption text-ink-tertiary">Caption 12/16</p>
            <p className="text-metric tabular font-semibold text-ink">1,284</p>
          </CardBody>
        </Card>
      </Section>

      <Dialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        title="Delete this lead?"
        description="The lead and its activity history will be hidden immediately and permanently removed after 30 days."
        size="md"
        footer={
          <>
            <Button variant="secondary" onClick={() => setDialogOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              onClick={() => {
                setDialogOpen(false);
                toast({ tone: 'error', title: 'Sample only', description: 'No lead was deleted.' });
              }}
            >
              Delete lead
            </Button>
          </>
        }
      >
        <p className="text-body text-ink-secondary">
          This is the confirmation pattern used for destructive actions. It cannot be triggered by
          accident from a hover menu without a second, explicit click.
        </p>
      </Dialog>
    </div>
  );
}
