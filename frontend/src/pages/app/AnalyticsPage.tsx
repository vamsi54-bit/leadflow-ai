import { useMemo, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { BarChart3, CalendarRange, Info } from 'lucide-react';
import { PageHeader } from '@/components/products/PageHeader';
import { QueryError } from '@/components/products/QueryError';
import { Card, CardBody, CardHeader } from '@/components/ui/Card';
import { MetricCard } from '@/components/ui/MetricCard';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { EmptyState } from '@/components/ui/EmptyState';
import { Skeleton } from '@/components/ui/Skeleton';
import { Tooltip } from '@/components/ui/Tooltip';
import { useAsync } from '@/hooks/useAsync';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { api } from '@/services';
import { LEAD_SOURCE_LABELS, LEAD_STATUS_LABELS } from '@/config/domain';
import type {
  BreakdownDimension,
  BreakdownItem,
  LeadSource,
  LeadStatus,
  TimeseriesPoint,
} from '@/types/api';
import {
  formatDate,
  formatHours,
  formatNumber,
  formatPercent,
  fromDaysAgo,
  toDateInput,
} from '@/utils/format';

const DAY = 86_400_000;

const tooltipStyle = {
  background: 'var(--color-surface)',
  border: '1px solid var(--color-border)',
  borderRadius: 8,
  fontSize: 12,
  color: 'var(--color-ink)',
  boxShadow: 'var(--shadow-md)',
} as const;

function labelForDate(value: unknown): string {
  return String(value ?? '').slice(5).replace('-', '/');
}

function DefinitionHint({ definition }: { definition: string }) {
  return (
    <Tooltip content={definition}>
      <span
        tabIndex={0}
        role="note"
        aria-label={`Definition: ${definition}`}
        className="inline-flex size-4 items-center justify-center rounded-full text-ink-tertiary hover:text-ink focus-visible:text-ink"
      >
        <Info className="size-3.5" strokeWidth={1.75} aria-hidden />
      </span>
    </Tooltip>
  );
}

function LegendKey({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-caption text-ink-tertiary">
      <span className={`size-2 rounded-full ${color}`} aria-hidden />
      {label}
    </span>
  );
}

function DataTable({
  caption,
  columns,
  rows,
}: {
  caption: string;
  columns: string[];
  rows: Array<Array<string | number>>;
}) {
  return (
    <details className="mt-3 text-caption">
      <summary className="cursor-pointer text-ink-tertiary hover:text-ink">View data table</summary>
      <div className="mt-2 overflow-x-auto rounded-md border border-border">
        <table className="w-full border-collapse">
          <caption className="sr-only">{caption}</caption>
          <thead className="bg-surface-subtle">
            <tr>
              {columns.map((column) => (
                <th
                  key={column}
                  scope="col"
                  className="px-2.5 py-1.5 text-left font-medium text-ink-tertiary"
                >
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {rows.map((row) => (
              <tr key={row.join('|')}>
                {row.map((cell, index) => (
                  <td key={index} className="px-2.5 py-1.5 text-ink-secondary tabular">
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

export function AnalyticsPage() {
  useDocumentTitle('Analytics');
  const [range, setRange] = useState(() => ({
    from: fromDaysAgo(30),
    to: toDateInput(new Date()),
  }));
  const [customFrom, setCustomFrom] = useState(range.from);
  const [customTo, setCustomTo] = useState(range.to);
  const [rangeError, setRangeError] = useState<string | null>(null);

  const analytics = useAsync(async () => {
    const spanDays =
      Math.round(
        (new Date(`${range.to}T00:00:00`).getTime() -
          new Date(`${range.from}T00:00:00`).getTime()) /
          DAY,
      ) + 1;
    const interval = spanDays > 60 ? 'week' : 'day';
    const [overview, timeseries, status, source, followUps] = await Promise.all([
      api.analytics.overview(range),
      api.analytics.timeseries(range, interval),
      api.analytics.breakdown(range, 'status'),
      api.analytics.breakdown(range, 'source'),
      api.analytics.followUps(range),
    ]);
    return { overview, timeseries, status, source, followUps, interval };
  }, [range.from, range.to]);

  const applyPreset = (days: number) => {
    const next = { from: fromDaysAgo(days), to: toDateInput(new Date()) };
    setRange(next);
    setCustomFrom(next.from);
    setCustomTo(next.to);
    setRangeError(null);
  };

  const applyCustom = () => {
    if (!customFrom || !customTo) {
      setRangeError('Choose both a start and an end date.');
      return;
    }
    if (customFrom > customTo) {
      setRangeError('The start date must be on or before the end date.');
      return;
    }
    setRangeError(null);
    setRange({ from: customFrom, to: customTo });
  };

  if (analytics.error) {
    return (
      <div className="space-y-4">
        <PageHeader title="Analytics" description="Conversion, response time and source mix." />
        <Card>
          <QueryError error={analytics.error} onRetry={analytics.refresh} />
        </Card>
      </div>
    );
  }

  const data = analytics.data;
  const overview = data?.overview;
  const points = data?.timeseries.points ?? [];
  const statusItems = data?.status.items ?? [];
  const sourceItems = data?.source.items ?? [];
  const followUpPoints = data?.followUps.points ?? [];

  const trendCreated = points.reduce((sum, point) => sum + point.created, 0);
  const trendConverted = points.reduce((sum, point) => sum + point.converted, 0);
  const followUpCompleted = followUpPoints.reduce((sum, point) => sum + point.completed, 0);
  const followUpOverdue = followUpPoints.reduce((sum, point) => sum + point.overdue, 0);

  const topStatus = useMemo(
    () => [...statusItems].sort((a, b) => b.count - a.count)[0],
    [statusItems],
  );
  const topSource = useMemo(
    () => [...sourceItems].sort((a, b) => b.count - a.count)[0],
    [sourceItems],
  );

  const labelForBreakdown = (dimension: BreakdownDimension, item: BreakdownItem): string => {
    if (dimension === 'status') {
      return LEAD_STATUS_LABELS[item.key as LeadStatus] ?? item.label;
    }
    if (dimension === 'source') {
      return LEAD_SOURCE_LABELS[item.key as LeadSource] ?? item.label;
    }
    return item.label;
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="Analytics"
        description="Every figure is computed from the same leads and follow-ups shown elsewhere in the workspace."
      />

      <Card>
        <CardBody className="flex flex-wrap items-end gap-3">
          <div
            className="inline-flex rounded-md border border-border bg-surface p-0.5 shadow-xs"
            role="group"
            aria-label="Date range preset"
          >
            {[
              { days: 7, label: '7 days' },
              { days: 30, label: '30 days' },
              { days: 90, label: '90 days' },
            ].map((preset) => (
              <button
                key={preset.days}
                type="button"
                aria-pressed={
                  range.from === fromDaysAgo(preset.days) &&
                  range.to === toDateInput(new Date())
                }
                onClick={() => applyPreset(preset.days)}
                className="rounded-sm px-2.5 py-1.5 text-caption text-ink-tertiary transition-colors hover:text-ink aria-pressed:bg-surface-sunken aria-pressed:font-medium aria-pressed:text-ink"
              >
                {preset.label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-end gap-2">
            <Input
              label="From"
              type="date"
              value={customFrom}
              max={customTo}
              onChange={(event) => setCustomFrom(event.target.value)}
              className="w-full sm:w-36"
            />
            <Input
              label="To"
              type="date"
              value={customTo}
              min={customFrom}
              onChange={(event) => setCustomTo(event.target.value)}
              className="w-full sm:w-36"
            />
            <Button variant="secondary" onClick={applyCustom}>
              <CalendarRange className="size-3.5" strokeWidth={1.75} aria-hidden />
              Apply range
            </Button>
          </div>

          <p className="ml-auto text-caption text-ink-tertiary">
            {formatDate(`${range.from}T00:00:00`)} – {formatDate(`${range.to}T00:00:00`)}
            {overview ? ` · ${overview.period.timezone}` : ''}
          </p>
          {rangeError ? (
            <p className="w-full text-caption text-danger-600" role="alert">
              {rangeError}
            </p>
          ) : null}
        </CardBody>
      </Card>

      {analytics.loading && !data ? (
        <AnalyticsSkeleton />
      ) : data && overview ? (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
            <MetricCard
              label="Active leads"
              value={formatNumber(overview.total_leads)}
              hint={`${formatPercent(overview.conversion_rate_all_time)} all-time conversion`}
            />
            <MetricCard
              label="Enquiries in period"
              value={formatNumber(overview.enquiries_in_period)}
              hint={`${formatNumber(overview.converted_in_period)} converted in range`}
            />
            <MetricCard
              label="Cohort conversion"
              value={formatPercent(overview.cohort_conversion_rate)}
              hint="Created in range and converted"
            />
            <MetricCard
              label="Follow-up completion"
              value={formatPercent(overview.follow_up_completion_rate)}
              hint="Due in range"
            />
            <MetricCard
              label="First response"
              value={formatHours(overview.avg_time_to_first_follow_up_hours)}
              hint="Average enquiry → first follow-up"
            />
          </div>

          <div className="grid gap-4 xl:grid-cols-2">
            <Card>
              <CardHeader
                title={
                  <span className="inline-flex items-center gap-1.5">
                    Acquisition trend
                    <DefinitionHint definition="Enquiries created in each day or week bucket, and how many of those same enquiries have since converted. Current status counts the conversion even if it happened later." />
                  </span>
                }
                description={`Created and converted per ${data.interval}, ${formatDate(`${range.from}T00:00:00`)} – ${formatDate(`${range.to}T00:00:00`)}.`}
              />
              <CardBody>
                {points.some((point) => point.created > 0 || point.converted > 0) ? (
                  <figure>
                    <div className="mb-2 flex flex-wrap items-center gap-3">
                      <LegendKey color="bg-accent-500" label="Enquiries" />
                      <LegendKey color="bg-success-600" label="Converted" />
                    </div>
                    <div className="h-[240px] w-full" aria-hidden>
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart accessibilityLayer={false} data={points} margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
                          <defs>
                            <linearGradient id="analyticsCreated" x1="0" y1="0" x2="0" y2="1">
                              <stop offset="0%" stopColor="var(--color-accent-500)" stopOpacity={0.18} />
                              <stop offset="100%" stopColor="var(--color-accent-500)" stopOpacity={0} />
                            </linearGradient>
                            <linearGradient id="analyticsConverted" x1="0" y1="0" x2="0" y2="1">
                              <stop offset="0%" stopColor="var(--color-success-600)" stopOpacity={0.16} />
                              <stop offset="100%" stopColor="var(--color-success-600)" stopOpacity={0} />
                            </linearGradient>
                          </defs>
                          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--color-border)" />
                          <XAxis
                            dataKey="bucket_start"
                            tickLine={false}
                            axisLine={false}
                            minTickGap={24}
                            tick={{ fill: 'var(--color-ink-tertiary)', fontSize: 11 }}
                            tickFormatter={labelForDate}
                          />
                          <YAxis
                            allowDecimals={false}
                            width={30}
                            tickLine={false}
                            axisLine={false}
                            tick={{ fill: 'var(--color-ink-tertiary)', fontSize: 11 }}
                          />
                          <RechartsTooltip contentStyle={tooltipStyle} labelFormatter={labelForDate} />
                          <Area
                            type="monotone"
                            dataKey="created"
                            name="Enquiries"
                            stroke="var(--color-accent-500)"
                            strokeWidth={2}
                            fill="url(#analyticsCreated)"
                          />
                          <Area
                            type="monotone"
                            dataKey="converted"
                            name="Converted"
                            stroke="var(--color-success-600)"
                            strokeWidth={2}
                            fill="url(#analyticsConverted)"
                          />
                        </AreaChart>
                      </ResponsiveContainer>
                    </div>
                    <figcaption className="mt-1 text-caption text-ink-tertiary">
                      {formatNumber(trendCreated)} enquiries created, {formatNumber(trendConverted)}{' '}
                      of them now converted, across {points.length} buckets.
                    </figcaption>
                    <DataTable
                      caption="Acquisition trend data"
                      columns={['Period', 'Enquiries', 'Converted']}
                      rows={points.map((point: TimeseriesPoint) => [
                        point.bucket_start,
                        point.created,
                        point.converted,
                      ])}
                    />
                  </figure>
                ) : (
                  <EmptyState
                    icon={<BarChart3 />}
                    title="No enquiries in this range"
                    description="Choose a wider range to see acquisition data."
                  />
                )}
              </CardBody>
            </Card>

            <Card>
              <CardHeader
                title={
                  <span className="inline-flex items-center gap-1.5">
                    Pipeline by status
                    <DefinitionHint definition="Counts every lead in the workspace by current status, including archived. Percentages use all leads as the denominator." />
                  </span>
                }
                description="Where the whole workspace sits right now, not just this range."
              />
              <CardBody>
                {statusItems.length > 0 ? (
                  <figure>
                    <div className="h-[240px] w-full" aria-hidden>
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart
                          accessibilityLayer={false}
                          data={statusItems.map((item) => ({
                            ...item,
                            label: labelForBreakdown('status', item),
                          }))}
                          layout="vertical"
                          margin={{ top: 0, right: 16, bottom: 0, left: 8 }}
                        >
                          <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="var(--color-border)" />
                          <XAxis
                            type="number"
                            allowDecimals={false}
                            tickLine={false}
                            axisLine={false}
                            tick={{ fill: 'var(--color-ink-tertiary)', fontSize: 11 }}
                          />
                          <YAxis
                            type="category"
                            dataKey="label"
                            width={80}
                            tickLine={false}
                            axisLine={false}
                            tick={{ fill: 'var(--color-ink-secondary)', fontSize: 11 }}
                          />
                          <RechartsTooltip contentStyle={tooltipStyle} />
                          <Bar dataKey="count" name="Leads" fill="var(--color-accent-500)" radius={[0, 4, 4, 0]} barSize={16} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                    <figcaption className="mt-1 text-caption text-ink-tertiary">
                      {topStatus
                        ? `${labelForBreakdown('status', topStatus)} is the largest group with ${formatNumber(topStatus.count)} leads (${formatPercent(topStatus.percent)}).`
                        : 'No status data.'}
                    </figcaption>
                    <DataTable
                      caption="Leads by status"
                      columns={['Status', 'Leads', 'Share']}
                      rows={statusItems.map((item) => [
                        labelForBreakdown('status', item),
                        item.count,
                        formatPercent(item.percent),
                      ])}
                    />
                  </figure>
                ) : (
                  <EmptyState
                    icon={<BarChart3 />}
                    title="No lead status data"
                    description="Add leads to see the pipeline breakdown."
                  />
                )}
              </CardBody>
            </Card>

            <Card>
              <CardHeader
                title={
                  <span className="inline-flex items-center gap-1.5">
                    Enquiries by source
                    <DefinitionHint definition="Enquiries created in the selected range, grouped by source. Percentages use enquiries in the range as the denominator." />
                  </span>
                }
                description="Which channels brought people in during this range."
              />
              <CardBody>
                {sourceItems.length > 0 ? (
                  <figure>
                    <div className="h-[240px] w-full" aria-hidden>
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart
                          accessibilityLayer={false}
                          data={sourceItems.map((item) => ({
                            ...item,
                            label: labelForBreakdown('source', item),
                          }))}
                          layout="vertical"
                          margin={{ top: 0, right: 16, bottom: 0, left: 8 }}
                        >
                          <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="var(--color-border)" />
                          <XAxis
                            type="number"
                            allowDecimals={false}
                            tickLine={false}
                            axisLine={false}
                            tick={{ fill: 'var(--color-ink-tertiary)', fontSize: 11 }}
                          />
                          <YAxis
                            type="category"
                            dataKey="label"
                            width={90}
                            tickLine={false}
                            axisLine={false}
                            tick={{ fill: 'var(--color-ink-secondary)', fontSize: 11 }}
                          />
                          <RechartsTooltip contentStyle={tooltipStyle} />
                          <Bar dataKey="count" name="Enquiries" fill="var(--color-accent-500)" radius={[0, 4, 4, 0]} barSize={16} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                    <figcaption className="mt-1 text-caption text-ink-tertiary">
                      {topSource
                        ? `${labelForBreakdown('source', topSource)} brought the most enquiries: ${formatNumber(topSource.count)} (${formatPercent(topSource.percent)}).`
                        : 'No source data.'}
                    </figcaption>
                    <DataTable
                      caption="Enquiries by source"
                      columns={['Source', 'Enquiries', 'Share']}
                      rows={sourceItems.map((item) => [
                        labelForBreakdown('source', item),
                        item.count,
                        formatPercent(item.percent),
                      ])}
                    />
                  </figure>
                ) : (
                  <EmptyState
                    icon={<BarChart3 />}
                    title="No enquiries in this range"
                    description="Source mix appears once enquiries fall inside the range."
                  />
                )}
              </CardBody>
            </Card>

            <Card>
              <CardHeader
                title={
                  <span className="inline-flex items-center gap-1.5">
                    Follow-up outcomes
                    <DefinitionHint definition="Follow-ups due in each bucket, split into completed and still-open overdue. Completion rate = completed ÷ (completed + cancelled + open overdue)." />
                  </span>
                }
                description={`${formatPercent(data.followUps.completion_rate)} completion · ${formatNumber(data.followUps.pending_open)} open`}
              />
              <CardBody>
                {followUpPoints.some((point) => point.completed > 0 || point.overdue > 0) ? (
                  <figure>
                    <div className="mb-2 flex flex-wrap items-center gap-3">
                      <LegendKey color="bg-success-600" label="Completed" />
                      <LegendKey color="bg-danger-600" label="Open overdue" />
                    </div>
                    <div className="h-[240px] w-full" aria-hidden>
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart accessibilityLayer={false} data={followUpPoints} margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
                          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--color-border)" />
                          <XAxis
                            dataKey="bucket_start"
                            tickLine={false}
                            axisLine={false}
                            minTickGap={24}
                            tick={{ fill: 'var(--color-ink-tertiary)', fontSize: 11 }}
                            tickFormatter={labelForDate}
                          />
                          <YAxis
                            allowDecimals={false}
                            width={30}
                            tickLine={false}
                            axisLine={false}
                            tick={{ fill: 'var(--color-ink-tertiary)', fontSize: 11 }}
                          />
                          <RechartsTooltip contentStyle={tooltipStyle} labelFormatter={labelForDate} />
                          <Bar dataKey="completed" name="Completed" fill="var(--color-success-600)" radius={[3, 3, 0, 0]} />
                          <Bar dataKey="overdue" name="Open overdue" fill="var(--color-danger-600)" radius={[3, 3, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                    <figcaption className="mt-1 text-caption text-ink-tertiary">
                      {formatNumber(followUpCompleted)} completed and {formatNumber(followUpOverdue)}{' '}
                      still-open overdue follow-ups in these buckets.
                    </figcaption>
                    <DataTable
                      caption="Follow-up outcomes"
                      columns={['Period', 'Completed', 'Open overdue']}
                      rows={followUpPoints.map((point) => [
                        point.bucket_start,
                        point.completed,
                        point.overdue,
                      ])}
                    />
                  </figure>
                ) : (
                  <EmptyState
                    icon={<BarChart3 />}
                    title="No follow-up outcomes in this range"
                    description="Follow-ups due inside the range will appear here."
                  />
                )}
              </CardBody>
            </Card>
          </div>

          <div className="rounded-lg border border-border bg-surface-subtle px-4 py-3 text-caption text-ink-tertiary">
            <p className="font-medium text-ink-secondary">How these numbers are calculated</p>
            <ul className="mt-1.5 space-y-1">
              <li>Conversion rate: converted ÷ active leads. Archived leads are excluded.</li>
              <li>
                Cohort conversion: leads created in range that are now converted ÷ all leads
                created in range.
              </li>
              <li>
                Follow-up completion: completed ÷ (completed + cancelled + open overdue) for
                follow-ups due in range.
              </li>
              <li>
                First response: average hours between enquiry creation and the first follow-up
                scheduled for that lead. Shown as an em dash when there is no data.
              </li>
            </ul>
          </div>
        </>
      ) : null}
    </div>
  );
}

function AnalyticsSkeleton() {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        {Array.from({ length: 5 }).map((_, index) => (
          <div key={index} className="rounded-lg border border-border bg-surface px-5 py-4">
            <Skeleton className="h-3.5 w-24" />
            <Skeleton className="mt-3 h-7 w-16" />
            <Skeleton className="mt-2 h-3 w-24" />
          </div>
        ))}
      </div>
      <div className="grid gap-4 xl:grid-cols-2">
        {Array.from({ length: 4 }).map((_, index) => (
          <Skeleton key={index} className="h-[330px] w-full rounded-lg" />
        ))}
      </div>
    </div>
  );
}
