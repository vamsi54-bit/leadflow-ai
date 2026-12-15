import { useState } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  ArrowRight,
  CalendarClock,
  CircleAlert,
  Plus,
  TrendingUp,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { PageHeader } from '@/components/products/PageHeader';
import { Notice } from '@/components/products/Notice';
import { QueryError } from '@/components/products/QueryError';
import { MetricCard } from '@/components/ui/MetricCard';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { EmptyState } from '@/components/ui/EmptyState';
import { Button } from '@/components/ui/Button';
import { ActivityTimeline } from '@/components/products/ActivityTimeline';
import { LeadFormDialog } from '@/components/products/LeadFormDialog';
import { useAsync } from '@/hooks/useAsync';
import { useAuth } from '@/auth/auth-context';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { api } from '@/services';
import {
  formatDateTime,
  formatNumber,
  formatPercent,
  formatRelative,
} from '@/utils/format';
const PERIODS = [
  { days: 7, label: '7 days' },
  { days: 30, label: '30 days' },
  { days: 90, label: '90 days' },
];

export function DashboardPage() {
  useDocumentTitle('Dashboard');
  const { user } = useAuth();
  const [days, setDays] = useState(7);
  const [addOpen, setAddOpen] = useState(false);

  const dashboard = useAsync(async () => {
    const [summary, trends, sources, followUps, activity] = await Promise.all([
      api.dashboard.summary(days),
      api.dashboard.trends(days),
      api.dashboard.sources(days),
      api.dashboard.upcomingFollowUps(6),
      api.dashboard.recentActivity(8),
    ]);
    return { summary, trends, sources, followUps, activity };
  }, [days]);

  const owners = useAsync(() => api.meta.owners(), []);

  if (dashboard.error) {
    return (
      <div className="space-y-5">
        <PageHeader title="Dashboard" />
        <Card>
          <QueryError error={dashboard.error} onRetry={dashboard.refresh} />
        </Card>
      </div>
    );
  }

  const data = dashboard.data;
  const points = data?.trends.points ?? [];
  const totalCreated = points.reduce((sum, point) => sum + point.created, 0);
  const totalConverted = points.reduce((sum, point) => sum + point.converted, 0);
  const hasTrend = totalCreated > 0;
  const sources = data?.sources.items ?? [];
  const followUps = data?.followUps ?? [];

  return (
    <div className="space-y-5">
      <PageHeader
        title={user ? `Dashboard` : 'Dashboard'}
        description={`A read on ${user?.organization.display_name ?? 'the workspace'} for the last ${days} days.`}
        actions={
          <>
            <div
              className="inline-flex rounded-md border border-border bg-surface p-0.5 shadow-xs"
              role="group"
              aria-label="Dashboard period"
            >
              {PERIODS.map((period) => (
                <button
                  key={period.days}
                  type="button"
                  onClick={() => setDays(period.days)}
                  aria-pressed={days === period.days}
                  className={
                    days === period.days
                      ? 'rounded-sm bg-surface-sunken px-2.5 py-1 text-caption font-medium text-ink'
                      : 'rounded-sm px-2.5 py-1 text-caption text-ink-tertiary transition-colors hover:text-ink'
                  }
                >
                  {period.label}
                </button>
              ))}
            </div>
            <Button
              onClick={() => setAddOpen(true)}
              disabled={!owners.data}
              size="sm"
            >
              <Plus className="size-3.5" strokeWidth={2} aria-hidden />
              Add lead
            </Button>
          </>
        }
      />

      {user?.organization.is_demo ? (
        <Notice
          title="You are in the demo workspace"
          action={
            <Link
              to="/app/settings"
              className="text-small font-medium text-accent-700 hover:text-accent-600"
            >
              Clear data
            </Link>
          }
        >
          {user.organization.display_name || user.organization.name} is a demo workspace. Its
          records are stored on the server and can be cleared from Settings.
        </Notice>
      ) : null}

      {dashboard.loading && !data ? (
        <DashboardSkeleton />
      ) : data ? (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
            <MetricCard
              label="Active leads"
              value={formatNumber(data.summary.total_leads)}
              hint="Archived excluded"
            />
            <MetricCard
              label="New enquiries"
              value={formatNumber(data.summary.new_leads)}
              hint={`Last ${days} days`}
            />
            <MetricCard
              label="Follow-ups due"
              value={formatNumber(data.summary.follow_ups_due)}
              hint={
                data.summary.follow_ups_overdue > 0
                  ? `${formatNumber(data.summary.follow_ups_overdue)} overdue`
                  : 'Nothing overdue'
              }
            />
            <MetricCard
              label="Converted"
              value={formatNumber(data.summary.converted_leads)}
              hint={`${formatPercent(data.summary.conversion_rate)} of active leads`}
            />
            <MetricCard
              label="Conversion rate"
              value={formatPercent(data.summary.conversion_rate)}
              hint="Converted ÷ active leads"
              emphasis
              className="col-span-2 md:col-span-1"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1.6fr_0.4fr]">
            <Card>
              <CardHeader
                title="Acquisition trend"
                description={`Enquiries created and converted per day, last ${days} days.`}
              />
              <CardBody>
                {hasTrend ? (
                  <figure>
                    <div className="h-[260px] w-full" aria-hidden>
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart
                          accessibilityLayer={false}
                          data={points}
                          margin={{ top: 8, right: 8, bottom: 0, left: -22 }}
                        >
                          <defs>
                            <linearGradient id="createdFill" x1="0" y1="0" x2="0" y2="1">
                              <stop offset="0%" stopColor="var(--color-accent-500)" stopOpacity={0.18} />
                              <stop offset="100%" stopColor="var(--color-accent-500)" stopOpacity={0} />
                            </linearGradient>
                            <linearGradient id="convertedFill" x1="0" y1="0" x2="0" y2="1">
                              <stop offset="0%" stopColor="var(--color-success-600)" stopOpacity={0.16} />
                              <stop offset="100%" stopColor="var(--color-success-600)" stopOpacity={0} />
                            </linearGradient>
                          </defs>
                          <CartesianGrid
                            strokeDasharray="3 3"
                            vertical={false}
                            stroke="var(--color-border)"
                          />
                          <XAxis
                            dataKey="date"
                            tickLine={false}
                            axisLine={false}
                            minTickGap={28}
                            tick={{ fill: 'var(--color-ink-tertiary)', fontSize: 11 }}
                            tickFormatter={(value: string) => value.slice(5).replace('-', '/')}
                          />
                          <YAxis
                            allowDecimals={false}
                            tickLine={false}
                            axisLine={false}
                            width={30}
                            tick={{ fill: 'var(--color-ink-tertiary)', fontSize: 11 }}
                          />
                          <Tooltip
                            contentStyle={{
                              background: 'var(--color-surface)',
                              border: '1px solid var(--color-border)',
                              borderRadius: 8,
                              fontSize: 12,
                              color: 'var(--color-ink)',
                              boxShadow: 'var(--shadow-md)',
                            }}
                            labelFormatter={(label) => formatDateTime(`${String(label)}T09:00:00`)}
                          />
                          <Area
                            type="monotone"
                            dataKey="created"
                            name="Enquiries"
                            stroke="var(--color-accent-500)"
                            strokeWidth={2}
                            fill="url(#createdFill)"
                          />
                          <Area
                            type="monotone"
                            dataKey="converted"
                            name="Converted"
                            stroke="var(--color-success-600)"
                            strokeWidth={2}
                            fill="url(#convertedFill)"
                          />
                        </AreaChart>
                      </ResponsiveContainer>
                    </div>
                    <figcaption className="mt-2 text-caption text-ink-tertiary">
                      {formatNumber(totalCreated)} enquiries and {formatNumber(totalConverted)}{' '}
                      conversions in this period. The chart is hidden from screen readers; this
                      sentence is the equivalent summary.
                    </figcaption>
                  </figure>
                ) : (
                  <EmptyState
                    icon={<TrendingUp />}
                    title="No enquiries in this period"
                    description="Try a longer range, or add the first lead."
                    action={
                      <Button size="sm" onClick={() => setAddOpen(true)} disabled={!owners.data}>
                        Add a lead
                      </Button>
                    }
                  />
                )}
              </CardBody>
            </Card>

            <Card>
              <CardHeader title="Where they come from" description={`Enquiries in the last ${days} days.`} />
              <CardBody>
                {sources.length > 0 ? (
                  <ul className="space-y-3">
                    {sources.map((source) => (
                      <li key={source.source}>
                        <div className="flex items-baseline justify-between gap-2">
                          <span className="text-small text-ink">
                            {source.source === 'website_form'
                              ? 'Website form'
                              : source.source.replace('_', ' ')}
                          </span>
                          <span className="text-caption text-ink-tertiary tabular">
                            {formatNumber(source.count)} · {formatPercent(source.percent)}
                          </span>
                        </div>
                        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-surface-sunken">
                          <div
                            className="h-full rounded-full bg-accent-500"
                            style={{ width: `${Math.max(source.percent, 2)}%` }}
                          />
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="py-6 text-center text-small text-ink-tertiary">
                    No source data for this period.
                  </p>
                )}
              </CardBody>
            </Card>
          </div>

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            <Card>
              <CardHeader
                title="Next follow-ups"
                description="Earliest pending follow-ups across the workspace."
                actions={
                  <Link
                    to="/app/follow-ups"
                    className="inline-flex items-center gap-1 text-small font-medium text-accent-600 hover:text-accent-700"
                  >
                    All follow-ups
                    <ArrowRight className="size-3.5" strokeWidth={2} aria-hidden />
                  </Link>
                }
              />
              {followUps.length > 0 ? (
                <ul className="divide-y divide-border">
                  {followUps.map((followUp) => (
                    <li key={followUp.id} className="flex items-center gap-3 px-5 py-3">
                      <span
                        className={
                          followUp.is_overdue
                            ? 'flex size-8 shrink-0 items-center justify-center rounded-full border border-danger-100 bg-danger-50 text-danger-600'
                            : 'flex size-8 shrink-0 items-center justify-center rounded-full border border-border bg-surface-subtle text-ink-tertiary'
                        }
                      >
                        <CalendarClock className="size-4" strokeWidth={1.75} aria-hidden />
                      </span>
                      <div className="min-w-0 flex-1">
                        <Link
                          to={`/app/leads/${followUp.lead_id}`}
                          className="block truncate text-small font-medium text-ink hover:text-accent-700"
                        >
                          {followUp.lead_name}
                        </Link>
                        <p className="truncate text-caption text-ink-tertiary">
                          {formatDateTime(followUp.due_at)} · {followUp.assigned_to_name}
                        </p>
                      </div>
                      {followUp.is_overdue ? (
                        <span className="inline-flex items-center gap-1 rounded-full border border-danger-100 bg-danger-50 px-2 py-0.5 text-caption font-medium text-danger-700">
                          <CircleAlert className="size-3" strokeWidth={2} aria-hidden />
                          Overdue
                        </span>
                      ) : (
                        <span className="text-caption text-ink-tertiary">
                          {formatRelative(followUp.due_at)}
                        </span>
                      )}
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState
                  icon={<CalendarClock />}
                  title="No pending follow-ups"
                  description="Every scheduled follow-up has been completed or cancelled."
                />
              )}
            </Card>

            <Card>
              <CardHeader
                title="Recent activity"
                description="The latest changes across the workspace."
                actions={
                  <Link
                    to="/app/leads"
                    className="inline-flex items-center gap-1 text-small font-medium text-accent-600 hover:text-accent-700"
                  >
                    All leads
                    <ArrowRight className="size-3.5" strokeWidth={2} aria-hidden />
                  </Link>
                }
              />
              <CardBody>
                <ActivityTimeline
                  activities={data.activity}
                  emptyLabel="No activity yet. Changes to leads will appear here."
                />
              </CardBody>
            </Card>
          </div>
        </>
      ) : null}

      {user ? (
        <LeadFormDialog
          open={addOpen}
          onClose={() => setAddOpen(false)}
          lead={null}
          owners={owners.data ?? []}
          onSaved={() => {
            setAddOpen(false);
            dashboard.refresh();
          }}
        />
      ) : null}
    </div>
  );
}

function DashboardSkeleton() {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        {Array.from({ length: 5 }).map((_, index) => (
          <div
            key={index}
            className="rounded-lg border border-border bg-surface px-5 py-4 shadow-xs"
          >
            <Skeleton className="h-3.5 w-24" />
            <Skeleton className="mt-3 h-7 w-16" />
            <Skeleton className="mt-2 h-3 w-20" />
          </div>
        ))}
      </div>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1.6fr_0.4fr]">
        <Skeleton className="h-[340px] w-full rounded-lg" />
        <Skeleton className="h-[340px] w-full rounded-lg" />
      </div>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Skeleton className="h-[300px] w-full rounded-lg" />
        <Skeleton className="h-[300px] w-full rounded-lg" />
      </div>
    </div>
  );
}
