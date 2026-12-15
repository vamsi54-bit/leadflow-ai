import { beforeEach, describe, expect, it } from 'vitest';
import { mockApi } from './index';

const tomorrow = () => {
  const date = new Date();
  date.setDate(date.getDate() + 1);
  date.setHours(10, 0, 0, 0);
  return date.toISOString();
};

describe('mock adapter', () => {
  beforeEach(async () => {
    await mockApi.demo.reset();
  });

  it('produces the fixed dashboard distribution', async () => {
    const summary = await mockApi.dashboard.summary(7);
    expect(summary.total_leads).toBe(248);
    expect(summary.new_leads).toBe(42);
    expect(summary.follow_ups_due).toBe(18);
    expect(summary.follow_ups_overdue).toBe(4);
    expect(summary.converted_leads).toBe(67);
    expect(summary.conversion_rate).toBe(27.0);
  });

  it('derives trends and sources from the same lead set', async () => {
    const [trends, sources] = await Promise.all([
      mockApi.dashboard.trends(7),
      mockApi.dashboard.sources(7),
    ]);
    expect(trends.points).toHaveLength(7);
    expect(trends.points.reduce((sum, point) => sum + point.created, 0)).toBe(42);
    trends.points.forEach((point) => expect(point.converted).toBeLessThanOrEqual(point.created));
    expect(sources.items.reduce((sum, item) => sum + item.count, 0)).toBe(42);
    expect(sources.items.reduce((sum, item) => sum + item.percent, 0)).toBeCloseTo(100, 0);
  });

  it('filters, searches and paginates leads', async () => {
    const all = await mockApi.leads.list({ page_size: 100 });
    expect(all.total).toBe(248);

    const archived = await mockApi.leads.list({ status: ['archived'] });
    expect(archived.total).toBe(6);

    const search = await mockApi.leads.list({ q: 'JEE', page_size: 100 });
    expect(search.total).toBeGreaterThan(0);
    search.items.forEach((lead) => {
      const haystack = [lead.name, lead.email, lead.phone, lead.course_interest].join(' ').toLowerCase();
      expect(haystack).toContain('jee');
    });

    const firstPage = await mockApi.leads.list({ page: 1, page_size: 25 });
    const secondPage = await mockApi.leads.list({ page: 2, page_size: 25 });
    expect(firstPage.items).toHaveLength(25);
    expect(secondPage.items[0].id).not.toBe(firstPage.items[0].id);
  });

  it('rejects duplicate contact details unless explicitly overridden', async () => {
    const existing = (await mockApi.leads.list({ page_size: 1 })).items[0];
    await expect(
      mockApi.leads.create({
        name: 'Duplicate Parent',
        email: existing.email,
        phone: null,
      }),
    ).rejects.toMatchObject({ status: 409, code: 'conflict' });

    const created = await mockApi.leads.create(
      { name: 'Duplicate Parent', email: existing.email, phone: null },
      { allow_duplicate: true },
    );
    expect(created.status).toBe('new');
  });

  it('enforces one pending follow-up per lead and records completion', async () => {
    const lead = (await mockApi.leads.list({ status: ['new'], page_size: 1 })).items[0];
    const followUp = await mockApi.followUps.create({
      lead_id: lead.id,
      due_at: tomorrow(),
      notes: 'Call about fees.',
    });
    expect(followUp.status).toBe('pending');

    await expect(
      mockApi.followUps.create({ lead_id: lead.id, due_at: tomorrow() }),
    ).rejects.toMatchObject({ status: 409, code: 'duplicate_pending_follow_up' });

    await mockApi.followUps.complete(followUp.id);
    const detail = await mockApi.leads.get(lead.id);
    expect(detail.counts.follow_ups_pending).toBe(0);
    expect(detail.counts.follow_ups_completed).toBeGreaterThanOrEqual(1);
    expect(detail.last_contacted_at).not.toBeNull();
  });

  it('reopens a completed follow-up that has no open successor', async () => {
    const completed = await mockApi.followUps.list({ scope: 'completed' });
    const target = completed.items[0];
    await mockApi.followUps.reopen(target.id);
    const pending = await mockApi.followUps.list({ lead_id: target.lead_id });
    expect(pending.items.find((item) => item.id === target.id)?.status).toBe('pending');

    await expect(
      mockApi.followUps.create({ lead_id: target.lead_id, due_at: tomorrow() }),
    ).rejects.toMatchObject({ status: 409, code: 'duplicate_pending_follow_up' });
  });

  it('merges a duplicate public enquiry instead of creating a second lead', async () => {
    const existing = (await mockApi.leads.list({ page_size: 1 })).items[0];
    const before = (await mockApi.leads.list({ page_size: 100 })).total;
    const result = await mockApi.publicForm.submit('verma-academy-demo', {
      name: 'Returning Parent',
      email: existing.email,
      phone: null,
      message: 'Following up on my earlier enquiry.',
    });
    expect(result.duplicate).toBe(true);
    const after = (await mockApi.leads.list({ page_size: 100 })).total;
    expect(after).toBe(before);
  });

  it('applies a eligible AI suggestion to the lead', async () => {
    const suggestions = await mockApi.ai.suggestions();
    const categorization = suggestions.items.find((item) => item.kind === 'categorization');
    expect(categorization).toBeDefined();
    if (!categorization) return;

    const result = await mockApi.ai.apply(categorization.id);
    expect(result.suggestion.status).toBe('applied');
    expect(result.lead?.course_interest).toBe(String(categorization.content.course_category));
    expect(result.lead?.priority).toBe(String(categorization.content.priority));
  });

  it('computes analytics without implying data it does not have', async () => {
    const range = { from: '2026-01-01', to: '2030-12-31' };
    const overview = await mockApi.analytics.overview(range);
    expect(overview.total_leads).toBe(248);
    expect(overview.conversion_rate_all_time).toBe(27.0);
    expect(overview.cohort_conversion_rate).toBeLessThanOrEqual(100);
    expect(overview.follow_up_completion_rate).toBeGreaterThan(0);

    const series = await mockApi.analytics.timeseries(
      { from: '2026-01-01', to: '2026-01-31' },
      'day',
    );
    expect(series.points).toHaveLength(31);
  });
});
