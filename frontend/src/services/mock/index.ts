import {
  DEMO_EMAIL,
  DEMO_PASSWORD,
  LEAD_PRIORITY_LABELS,
  LEAD_PRIORITY_RANK,
  LEAD_SOURCE_LABELS,
  LEAD_STATUS_LABELS,
  LEAD_TRANSITIONS,
  TEMPLATE_VARIABLES,
} from '@/config/domain';
import type {
  Activity,
  AISuggestion,
  AnalyticsOverview,
  BreakdownDimension,
  BreakdownItem,
  BulkAction,
  DemoResetResult,
  FollowUp,
  FollowUpAnalytics,
  FollowUpList,
  FollowUpScope,
  Lead,
  LeadDetail,
  LeadPriority,
  LeadSource,
  LeadStatus,
  Note,
  Paginated,
  PublicFormInfo,
  SourcePoint,
  TimeseriesPoint,
  TrendPoint,
} from '@/types/api';
import type { Api } from '../contracts';
import { ApiError } from '../errors';
import { buildSeed, DEMO_FORM_KEY, DEMO_ORGANIZATION, DEMO_OWNERS, type SeedData } from './fixtures';

const HOUR = 3_600_000;
const DAY = 86_400_000;

let state: SeedData = buildSeed();
let idCounter = 50_000;
/**
 * Mock auth still verifies a password against a known account. Real auth is a
 * Phase 7 concern, but accepting any password here would make the sign-in form
 * look broken rather than mocked.
 */
const accounts = new Map<string, string>([[DEMO_EMAIL, DEMO_PASSWORD]]);
/** The last address that asked for a reset, so demo mode can apply it. */
let pendingResetEmail: string | null = null;

function nextId(prefix: string): string {
  idCounter += 1;
  return `${prefix}0000000-0000-4000-8000-${String(idCounter).padStart(12, '0')}`;
}

function latency(): Promise<void> {
  const wait = import.meta.env.MODE === 'test' ? 0 : 120 + Math.round(Math.random() * 180);
  return new Promise((resolve) => {
    setTimeout(resolve, wait);
  });
}

function startOfDay(value: Date = new Date()): Date {
  const date = new Date(value);
  date.setHours(0, 0, 0, 0);
  return date;
}

function endOfDay(value: Date = new Date()): Date {
  const date = new Date(value);
  date.setHours(23, 59, 59, 999);
  return date;
}

function dateKey(value: Date): string {
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, '0');
  const day = String(value.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function parseDay(key: string): Date {
  return new Date(`${key}T00:00:00`);
}

function round1(value: number): number {
  return Math.round(value * 10) / 10;
}

function percent(part: number, total: number): number {
  return total === 0 ? 0 : round1((part / total) * 100);
}

function sortBy<T>(items: T[], key: (item: T) => string | number, direction: 'asc' | 'desc' = 'asc'): T[] {
  return [...items].sort((a, b) => {
    const left = key(a);
    const right = key(b);
    if (left === right) return 0;
    const result = left > right ? 1 : -1;
    return direction === 'asc' ? result : -result;
  });
}

function paginate<T>(items: T[], page = 1, pageSize = 25): Paginated<T> {
  const size = Math.min(Math.max(pageSize, 1), 100);
  const total = items.length;
  const totalPages = Math.max(1, Math.ceil(total / size));
  const current = Math.min(Math.max(page, 1), totalPages);
  const start = (current - 1) * size;
  return {
    items: items.slice(start, start + size),
    total,
    page: current,
    page_size: size,
    total_pages: totalPages,
  };
}

function addActivity(
  leadId: string,
  type: Activity['type'],
  summary: string,
  actor: Activity['actor'] = { type: 'user', user_id: state.user.id, label: state.user.name },
  metadata: Record<string, unknown> | null = null,
): void {
  state.activities.unshift({
    id: nextId('e'),
    lead_id: leadId,
    actor,
    type,
    summary,
    metadata,
    created_at: new Date().toISOString(),
  });
}

function recomputeNextFollowUp(lead: Lead): void {
  const pending = state.followUps
    .filter((item) => item.lead_id === lead.id && item.status === 'pending')
    .sort((a, b) => a.due_at.localeCompare(b.due_at));
  lead.next_follow_up_at = pending[0]?.due_at ?? null;
}

function findLead(id: string): Lead {
  const lead = state.leads.find((item) => item.id === id);
  if (!lead) throw new ApiError(404, 'not_found', 'That lead no longer exists in this workspace.');
  return lead;
}

function findFollowUp(id: string): FollowUp {
  const followUp = state.followUps.find((item) => item.id === id);
  if (!followUp) throw new ApiError(404, 'not_found', 'That follow-up no longer exists.');
  return followUp;
}

function decorateFollowUp(followUp: FollowUp): FollowUp {
  return {
    ...followUp,
    is_overdue: followUp.status === 'pending' && new Date(followUp.due_at) < startOfDay(),
  };
}

function ownerFor(id: string | null | undefined): { id: string; name: string } {
  const owner = state.owners.find((item) => item.id === id) ?? state.owners[0];
  return { id: owner.id, name: owner.name };
}

function checkTransition(from: LeadStatus, to: LeadStatus): void {
  if (from === to) return;
  if (!LEAD_TRANSITIONS[from].includes(to)) {
    throw new ApiError(
      409,
      'invalid_transition',
      `A lead cannot move from ${LEAD_STATUS_LABELS[from]} to ${LEAD_STATUS_LABELS[to]}.`,
    );
  }
}

function duplicateLead(email: string | null | undefined, phone: string | null | undefined, excludeId?: string) {
  const normalizedEmail = email?.trim().toLowerCase() ?? null;
  const normalizedPhone = phone?.replace(/[^\d]/g, '') ?? null;
  return state.leads.find((lead) => {
    if (lead.id === excludeId || lead.status === 'archived') return false;
    const leadEmail = lead.email?.trim().toLowerCase() ?? null;
    const leadPhone = lead.phone?.replace(/[^\d]/g, '') ?? null;
    return (
      (normalizedEmail !== null && leadEmail === normalizedEmail) ||
      (normalizedPhone !== null && leadPhone === normalizedPhone)
    );
  });
}

function updateLeadRecord(lead: Lead, input: Partial<Lead>): Lead {
  if (input.email !== undefined || input.phone !== undefined) {
    const duplicate = duplicateLead(
      input.email ?? lead.email,
      input.phone ?? lead.phone,
      lead.id,
    );
    if (duplicate) {
      throw new ApiError(409, 'conflict', 'Another lead already uses that email or phone.', {
        lead_id: duplicate.id,
      });
    }
  }

  if (input.status && input.status !== lead.status) {
    checkTransition(lead.status, input.status);
  }

  const changes: string[] = [];
  (Object.keys(input) as Array<keyof Lead>).forEach((field) => {
    if (input[field] === undefined) return;
    const next = input[field];
    if (JSON.stringify(lead[field]) === JSON.stringify(next)) return;
    // The object is intentionally updated field by field below; this branch only
    // records which fields changed for the activity feed.
    changes.push(field);
  });

  if (input.status && input.status !== lead.status) {
    addActivity(
      lead.id,
      'status_changed',
      `Status changed from ${LEAD_STATUS_LABELS[lead.status]} to ${LEAD_STATUS_LABELS[input.status]}`,
      undefined,
      { from: lead.status, to: input.status },
    );
    lead.converted_at = input.status === 'converted' ? new Date().toISOString() : null;
    if (lead.status === 'new' && input.status !== 'archived') {
      lead.last_contacted_at = new Date().toISOString();
    }
    if (input.status === 'archived') {
      addActivity(lead.id, 'lead_archived', 'Lead archived');
      state.followUps
        .filter((item) => item.lead_id === lead.id && item.status === 'pending')
        .forEach((item) => {
          item.status = 'cancelled';
          item.updated_at = new Date().toISOString();
        });
    }
    if (lead.status === 'archived' && input.status !== 'archived') {
      addActivity(lead.id, 'lead_restored', 'Lead restored');
    }
  }
  if (input.priority && input.priority !== lead.priority) {
    addActivity(
      lead.id,
      'priority_changed',
      `Priority changed from ${LEAD_PRIORITY_LABELS[lead.priority]} to ${LEAD_PRIORITY_LABELS[input.priority]}`,
      undefined,
      { from: lead.priority, to: input.priority },
    );
  }
  if (input.owner_id && input.owner_id !== lead.owner_id) {
    const owner = ownerFor(input.owner_id);
    addActivity(lead.id, 'owner_changed', `Owner changed to ${owner.name}`, undefined, {
      from: lead.owner_id,
      to: owner.id,
    });
    lead.owner_id = owner.id;
    lead.owner_name = owner.name;
  }

  Object.assign(lead, input);
  lead.updated_at = new Date().toISOString();
  lead.last_activity_at = lead.updated_at;
  recomputeNextFollowUp(lead);
  if (changes.some((field) => !['status', 'priority', 'owner_id'].includes(field))) {
    if (!changes.includes('status') && !changes.includes('priority') && !changes.includes('owner_id')) {
      addActivity(lead.id, 'lead_updated', 'Lead details updated');
    }
  }
  return lead;
}

function leadScopeCounts(): FollowUpList['counts'] {
  const today = startOfDay();
  const tomorrow = new Date(today.getTime() + DAY);
  const pending = state.followUps.filter((item) => item.status === 'pending');
  return {
    today: pending.filter((item) => {
      const due = new Date(item.due_at);
      return due >= today && due < tomorrow;
    }).length,
    overdue: pending.filter((item) => new Date(item.due_at) < today).length,
    upcoming: pending.filter((item) => new Date(item.due_at) >= tomorrow).length,
    completed: state.followUps.filter((item) => item.status === 'completed').length,
  };
}

function range(fromKey: string, toKey: string): { from: Date; to: Date; fromKey: string; toKey: string } {
  const from = parseDay(fromKey);
  const to = endOfDay(parseDay(toKey));
  if (Number.isNaN(from.getTime()) || Number.isNaN(to.getTime()) || from > to) {
    const fallbackTo = endOfDay();
    const fallbackFrom = startOfDay(new Date(fallbackTo.getTime() - 29 * DAY));
    return { from: fallbackFrom, to: fallbackTo, fromKey: dateKey(fallbackFrom), toKey: dateKey(fallbackTo) };
  }
  return { from, to, fromKey, toKey };
}

function bucketStart(value: Date, interval: 'day' | 'week' | 'month'): Date {
  const date = startOfDay(value);
  if (interval === 'week') {
    const weekday = (date.getDay() + 6) % 7;
    date.setDate(date.getDate() - weekday);
  } else if (interval === 'month') {
    date.setDate(1);
  }
  return date;
}

function bucketKeys(from: Date, to: Date, interval: 'day' | 'week' | 'month'): Date[] {
  const keys: Date[] = [];
  let cursor = bucketStart(from, interval);
  while (cursor <= to && keys.length < 400) {
    keys.push(new Date(cursor));
    if (interval === 'day') cursor.setDate(cursor.getDate() + 1);
    else if (interval === 'week') cursor.setDate(cursor.getDate() + 7);
    else cursor.setMonth(cursor.getMonth() + 1);
  }
  return keys;
}

function activeLeads(): Lead[] {
  return state.leads.filter((lead) => lead.status !== 'archived');
}

function leadsCreatedBetween(from: Date, to: Date): Lead[] {
  return state.leads.filter((lead) => {
    const created = new Date(lead.created_at);
    return created >= from && created <= to;
  });
}

function computeSources(from: Date, to: Date): SourcePoint[] {
  const leads = leadsCreatedBetween(from, to);
  const counts = new Map<LeadSource, number>();
  leads.forEach((lead) => counts.set(lead.source, (counts.get(lead.source) ?? 0) + 1));
  return [...counts.entries()]
    .map(([source, count]) => ({ source, count, percent: percent(count, leads.length) }))
    .sort((a, b) => b.count - a.count);
}

function computeTrends(from: Date, to: Date, interval: 'day' | 'week' | 'month'): TimeseriesPoint[] {
  const points = bucketKeys(from, to, interval);
  return points.map((bucket) => {
    const end =
      interval === 'day'
        ? endOfDay(bucket)
        : new Date(new Date(bucket).setDate(bucket.getDate() + (interval === 'week' ? 6 : 0)));
    const bucketEnd =
      interval === 'month'
        ? endOfDay(new Date(bucket.getFullYear(), bucket.getMonth() + 1, 0))
        : endOfDay(end);
    const created = state.leads.filter((lead) => {
      const at = new Date(lead.created_at);
      return at >= bucket && at <= bucketEnd;
    });
    return {
      bucket_start: dateKey(bucket),
      created: created.length,
      converted: created.filter((lead) => lead.status === 'converted').length,
    };
  });
}

function completionRate(rangeFrom: Date, rangeTo: Date): number {
  const dueInRange = state.followUps.filter((item) => {
    const due = new Date(item.due_at);
    return due >= rangeFrom && due <= rangeTo;
  });
  const completed = dueInRange.filter((item) => item.status === 'completed').length;
  const cancelled = dueInRange.filter((item) => item.status === 'cancelled').length;
  const overdueOpen = dueInRange.filter(
    (item) => item.status === 'pending' && new Date(item.due_at) < startOfDay(),
  ).length;
  return percent(completed, completed + cancelled + overdueOpen);
}

function suggestionContent(suggestion: AISuggestion): Record<string, unknown> {
  return suggestion.content;
}

export const mockApi: Api = {
  auth: {
    async login(input) {
      await latency();
      const email = input.email.trim().toLowerCase();
      if (accounts.get(email) !== input.password) {
        throw new ApiError(401, 'invalid_credentials', 'Email or password is incorrect.');
      }
      state.user.last_login_at = new Date().toISOString();
      return {
        access_token: 'mock.access.token',
        refresh_token: 'mock.refresh.token',
        token_type: 'bearer',
        expires_in: 3600,
        user: structuredClone(state.user),
      };
    },
    async register(input) {
      await latency();
      if (
        !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(input.email) ||
        !/^(?=.*[A-Za-z])(?=.*\d).{10,128}$/.test(input.password)
      ) {
        throw new ApiError(422, 'validation_error', 'Check the email address and password.', [
          { field: 'password', issue: 'Use at least 10 characters with one letter and one number.' },
        ]);
      }
      const slug = input.organization_name
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-|-$/g, '');
      accounts.set(input.email.trim().toLowerCase(), input.password);
      state.user = {
        ...state.user,
        name: input.name,
        email: input.email.toLowerCase(),
        organization: {
          ...state.organization,
          name: input.organization_name,
          display_name: input.organization_name,
          slug: slug || 'workspace',
          is_demo: false,
          public_form_key: DEMO_FORM_KEY,
        },
      };
      return {
        access_token: 'mock.access.token',
        refresh_token: 'mock.refresh.token',
        token_type: 'bearer',
        expires_in: 3600,
        user: structuredClone(state.user),
      };
    },
    async forgotPassword(email) {
      await latency();
      const key = email.trim().toLowerCase();
      pendingResetEmail = accounts.has(key) ? key : null;
      return { message: 'If that account exists, a reset link has been sent.' };
    },
    async resetPassword(token, password) {
      await latency();
      if (token === 'expired' || token.trim().length < 6) {
        throw new ApiError(422, 'validation_error', 'This reset link is invalid or has expired.', [
          { field: 'token', issue: 'This reset link is invalid or has expired.' },
        ]);
      }
      if (pendingResetEmail && accounts.has(pendingResetEmail)) {
        accounts.set(pendingResetEmail, password);
      } else if (accounts.has(state.user.email.toLowerCase())) {
        // A reset link may be opened in a fresh tab, where the request that
        // created it is no longer in memory. The mock has one live account.
        accounts.set(state.user.email.toLowerCase(), password);
      }
      pendingResetEmail = null;
    },
    async me() {
      await latency();
      return structuredClone(state.user);
    },
    async logout() {
      await latency();
    },
  },

  organization: {
    async get() {
      await latency();
      const origin = typeof window === 'undefined' ? '' : window.location.origin;
      return {
        ...structuredClone(state.organization),
        public_form_url: `${origin}/enquiry/${state.organization.public_form_key}`,
      };
    },
    async update(input) {
      await latency();
      state.organization = { ...state.organization, ...input };
      state.user = { ...state.user, organization: state.organization };
      return structuredClone(state.organization);
    },
  },

  meta: {
    async enums() {
      await latency();
      return {
        lead_status: ['new', 'contacted', 'qualified', 'converted', 'lost', 'archived'],
        lead_priority: ['low', 'medium', 'high', 'urgent'],
        lead_source: ['website_form', 'referral', 'walk_in', 'phone', 'whatsapp', 'social', 'event', 'other'],
        contact_method: ['email', 'phone', 'whatsapp', 'sms'],
        course_suggestions: ['JEE', 'NEET', 'IELTS', 'Foundation', 'CUET', 'SAT', 'General enquiry'],
        follow_up_status: ['pending', 'completed', 'cancelled'],
      };
    },
    async owners() {
      await latency();
      return structuredClone(state.owners);
    },
  },

  leads: {
    async list(params = {}) {
      await latency();
      let items = [...state.leads];

      if (params.q?.trim()) {
        const query = params.q.trim().toLowerCase();
        items = items.filter((lead) =>
          [lead.name, lead.email, lead.phone, lead.course_interest]
            .filter(Boolean)
            .some((value) => value!.toLowerCase().includes(query)),
        );
      }
      if (params.status?.length) {
        items = items.filter((lead) => params.status!.includes(lead.status));
      } else {
        // Archived leads are opt-in: the default list and its count exclude them.
        items = items.filter((lead) => lead.status !== 'archived');
      }
      if (params.priority?.length) items = items.filter((lead) => params.priority!.includes(lead.priority));
      if (params.source?.length) items = items.filter((lead) => params.source!.includes(lead.source));
      if (params.owner_id) items = items.filter((lead) => lead.owner_id === params.owner_id);
      if (params.has_follow_up !== undefined) {
        items = items.filter((lead) => Boolean(lead.next_follow_up_at) === params.has_follow_up);
      }
      if (params.created_from) {
        const from = parseDay(params.created_from);
        items = items.filter((lead) => new Date(lead.created_at) >= from);
      }
      if (params.created_to) {
        const to = endOfDay(parseDay(params.created_to));
        items = items.filter((lead) => new Date(lead.created_at) <= to);
      }

      const [field = 'created_at', direction = 'desc'] = (params.sort ?? 'created_at:desc').split(':');
      const dir = direction === 'asc' ? 'asc' : 'desc';
      if (field === 'name') items = sortBy(items, (lead) => lead.name.toLowerCase(), dir);
      else if (field === 'priority') items = sortBy(items, (lead) => LEAD_PRIORITY_RANK[lead.priority], dir);
      else if (field === 'updated_at') items = sortBy(items, (lead) => lead.updated_at, dir);
      else if (field === 'last_activity_at') items = sortBy(items, (lead) => lead.last_activity_at, dir);
      else items = sortBy(items, (lead) => lead.created_at, dir);

      return paginate(
        items.map((lead) => ({ ...lead })),
        params.page,
        params.page_size,
      );
    },

    async get(id) {
      await latency();
      const lead = findLead(id);
      const leadNotes = state.notes.filter((note) => note.lead_id === id);
      const followUps = state.followUps.filter((item) => item.lead_id === id);
      const detail: LeadDetail = {
        ...lead,
        counts: {
          notes: leadNotes.length,
          follow_ups_pending: followUps.filter((item) => item.status === 'pending').length,
          follow_ups_completed: followUps.filter((item) => item.status === 'completed').length,
          ai_suggestions: state.suggestions.filter((item) => item.lead_id === id).length,
        },
        recent_activity: sortBy(
          state.activities.filter((item) => item.lead_id === id),
          (item) => item.created_at,
          'desc',
        ).slice(0, 8),
      };
      return detail;
    },

    async create(input, options) {
      await latency();
      if (!input.name.trim()) {
        throw new ApiError(422, 'validation_error', 'A name is required.', [
          { field: 'name', issue: 'Enter the lead’s name.' },
        ]);
      }
      if (!input.email && !input.phone) {
        throw new ApiError(422, 'validation_error', 'An email address or phone number is required.');
      }
      const duplicate = duplicateLead(input.email, input.phone);
      if (duplicate && !options?.allow_duplicate) {
        throw new ApiError(
          409,
          'conflict',
          `${duplicate.name} already uses that email or phone.`,
          { lead_id: duplicate.id },
        );
      }
      const nowIso = new Date().toISOString();
      const owner = ownerFor(input.owner_id);
      const lead: Lead = {
        id: nextId('b'),
        name: input.name.trim(),
        email: input.email?.trim() || null,
        phone: input.phone?.trim() || null,
        course_interest: input.course_interest?.trim() || null,
        preferred_contact_method: input.preferred_contact_method ?? null,
        message: input.message?.trim() || null,
        source: input.source ?? 'phone',
        status: 'new',
        priority: input.priority ?? 'medium',
        owner_id: owner.id,
        owner_name: owner.name,
        enquiry_count: 1,
        next_follow_up_at: null,
        last_contacted_at: null,
        last_activity_at: nowIso,
        converted_at: null,
        created_at: nowIso,
        updated_at: nowIso,
      };
      state.leads.unshift(lead);
      addActivity(lead.id, 'lead_created', 'Lead created manually', undefined, { source: lead.source });
      return { ...lead };
    },

    async update(id, input) {
      await latency();
      const lead = findLead(id);
      updateLeadRecord(lead, input);
      return { ...lead };
    },

    async remove(id) {
      await latency();
      findLead(id);
      state.leads = state.leads.filter((item) => item.id !== id);
      state.followUps
        .filter((item) => item.lead_id === id && item.status === 'pending')
        .forEach((item) => {
          item.status = 'cancelled';
        });
      state.leads.forEach((item) => recomputeNextFollowUp(item));
      state.activities = state.activities.filter((item) => item.lead_id !== id);
      state.notes = state.notes.filter((item) => item.lead_id !== id);
    },

    async bulk(ids, action: BulkAction, value) {
      await latency();
      const skipped: Array<{ id: string; reason: string }> = [];
      let updated = 0;
      ids.forEach((id) => {
        const lead = state.leads.find((item) => item.id === id);
        if (!lead) {
          skipped.push({ id, reason: 'not_found' });
          return;
        }
        try {
          if (action === 'archive') {
            if (lead.status === 'archived') {
              skipped.push({ id, reason: 'already_archived' });
              return;
            }
            updateLeadRecord(lead, { status: 'archived' });
          } else if (action === 'restore') {
            if (lead.status !== 'archived') {
              skipped.push({ id, reason: 'not_archived' });
              return;
            }
            updateLeadRecord(lead, { status: 'new' });
          } else if (action === 'set_status') {
            if (!value) throw new ApiError(422, 'validation_error', 'A target status is required.');
            updateLeadRecord(lead, { status: value as LeadStatus });
          } else if (action === 'set_priority') {
            if (!value) throw new ApiError(422, 'validation_error', 'A target priority is required.');
            updateLeadRecord(lead, { priority: value as LeadPriority });
          } else if (action === 'assign') {
            if (!value) throw new ApiError(422, 'validation_error', 'A target owner is required.');
            updateLeadRecord(lead, { owner_id: value });
          }
          updated += 1;
        } catch (error) {
          skipped.push({
            id,
            reason: error instanceof ApiError ? error.code : 'invalid_transition',
          });
        }
      });
      return { updated, skipped };
    },
  },

  notes: {
    async list(leadId) {
      await latency();
      findLead(leadId);
      return sortBy(
        state.notes.filter((note) => note.lead_id === leadId),
        (note) => note.created_at,
        'desc',
      ).map((note) => ({ ...note }));
    },
    async create(leadId, body) {
      await latency();
      const lead = findLead(leadId);
      if (!body.trim()) {
        throw new ApiError(422, 'validation_error', 'A note cannot be empty.');
      }
      const nowIso = new Date().toISOString();
      const note: Note = {
        id: nextId('n'),
        lead_id: leadId,
        author_name: state.user.name,
        body: body.trim(),
        created_at: nowIso,
        updated_at: nowIso,
      };
      state.notes.unshift(note);
      lead.last_activity_at = nowIso;
      lead.updated_at = nowIso;
      addActivity(leadId, 'note_added', 'Note added', undefined, { note_id: note.id });
      return { ...note };
    },
    async update(noteId, body) {
      await latency();
      const note = state.notes.find((item) => item.id === noteId);
      if (!note) throw new ApiError(404, 'not_found', 'That note no longer exists.');
      if (!body.trim()) throw new ApiError(422, 'validation_error', 'A note cannot be empty.');
      note.body = body.trim();
      note.updated_at = new Date().toISOString();
      addActivity(note.lead_id, 'note_updated', 'Note updated', undefined, { note_id: note.id });
      return { ...note };
    },
    async remove(noteId) {
      await latency();
      const note = state.notes.find((item) => item.id === noteId);
      if (!note) throw new ApiError(404, 'not_found', 'That note no longer exists.');
      state.notes = state.notes.filter((item) => item.id !== noteId);
      addActivity(note.lead_id, 'note_deleted', 'Note deleted');
    },
  },

  activity: {
    async list(leadId) {
      await latency();
      findLead(leadId);
      return sortBy(
        state.activities.filter((item) => item.lead_id === leadId),
        (item) => item.created_at,
        'desc',
      ).map((item) => ({ ...item }));
    },
  },

  followUps: {
    async list(params = {}) {
      await latency();
      const scope: FollowUpScope = params.scope ?? 'all';
      const today = startOfDay();
      const tomorrow = new Date(today.getTime() + DAY);
      let items = [...state.followUps];
      if (params.lead_id) items = items.filter((item) => item.lead_id === params.lead_id);
      if (params.assigned_to) items = items.filter((item) => item.assigned_to === params.assigned_to);
      if (scope === 'today') {
        items = items.filter(
          (item) =>
            item.status === 'pending' &&
            new Date(item.due_at) >= today &&
            new Date(item.due_at) < tomorrow,
        );
      } else if (scope === 'overdue') {
        items = items.filter(
          (item) => item.status === 'pending' && new Date(item.due_at) < today,
        );
      } else if (scope === 'upcoming') {
        items = items.filter(
          (item) => item.status === 'pending' && new Date(item.due_at) >= tomorrow,
        );
      } else if (scope === 'completed') {
        items = items.filter((item) => item.status === 'completed');
      }

      const [field = 'due_at', direction = 'asc'] = (params.sort ?? 'due_at:asc').split(':');
      if (field === 'due_at') items = sortBy(items, (item) => item.due_at, direction === 'desc' ? 'desc' : 'asc');
      else items = sortBy(items, (item) => item.created_at, direction === 'desc' ? 'desc' : 'asc');

      const page = paginate(items, params.page, params.page_size);
      return {
        ...page,
        items: page.items.map(decorateFollowUp),
        counts: leadScopeCounts(),
      };
    },

    async create(input) {
      await latency();
      const lead = findLead(input.lead_id);
      if (lead.status === 'archived') {
        throw new ApiError(409, 'invalid_transition', 'A follow-up cannot be scheduled for an archived lead.');
      }
      if (new Date(input.due_at).getTime() < Date.now() + 5 * 60_000) {
        throw new ApiError(422, 'validation_error', 'Choose a time at least five minutes from now.', [
          { field: 'due_at', issue: 'Choose a time at least five minutes from now.' },
        ]);
      }
      const existing = state.followUps.find(
        (item) => item.lead_id === input.lead_id && item.status === 'pending',
      );
      if (existing) {
        throw new ApiError(409, 'duplicate_pending_follow_up', 'This lead already has a pending follow-up.', {
          follow_up_id: existing.id,
          due_at: existing.due_at,
        });
      }
      const owner = ownerFor(input.assigned_to ?? lead.owner_id);
      const nowIso = new Date().toISOString();
      const followUp: FollowUp = {
        id: nextId('f'),
        lead_id: lead.id,
        lead_name: lead.name,
        assigned_to: owner.id,
        assigned_to_name: owner.name,
        notes: input.notes?.trim() || null,
        due_at: input.due_at,
        status: 'pending',
        is_overdue: false,
        completed_at: null,
        created_at: nowIso,
        updated_at: nowIso,
      };
      state.followUps.unshift(followUp);
      lead.last_activity_at = nowIso;
      lead.updated_at = nowIso;
      recomputeNextFollowUp(lead);
      addActivity(lead.id, 'follow_up_scheduled', 'Follow-up scheduled', undefined, {
        follow_up_id: followUp.id,
        due_at: followUp.due_at,
      });
      return decorateFollowUp(followUp);
    },

    async update(id, input) {
      await latency();
      const followUp = findFollowUp(id);
      if (followUp.status !== 'pending') {
        throw new ApiError(409, 'invalid_transition', 'Only a pending follow-up can be changed.');
      }
      if (input.due_at && new Date(input.due_at).getTime() < Date.now() + 5 * 60_000) {
        throw new ApiError(422, 'validation_error', 'Choose a time at least five minutes from now.', [
          { field: 'due_at', issue: 'Choose a time at least five minutes from now.' },
        ]);
      }
      if (input.notes !== undefined) followUp.notes = input.notes?.trim() || null;
      if (input.assigned_to) {
        const owner = ownerFor(input.assigned_to);
        followUp.assigned_to = owner.id;
        followUp.assigned_to_name = owner.name;
      }
      if (input.due_at) followUp.due_at = input.due_at;
      followUp.updated_at = new Date().toISOString();
      const lead = state.leads.find((item) => item.id === followUp.lead_id);
      if (lead) {
        lead.last_activity_at = followUp.updated_at;
        recomputeNextFollowUp(lead);
      }
      addActivity(followUp.lead_id, 'follow_up_rescheduled', 'Follow-up rescheduled', undefined, {
        follow_up_id: followUp.id,
        due_at: followUp.due_at,
      });
      return decorateFollowUp(followUp);
    },

    async complete(id) {
      await latency();
      const followUp = findFollowUp(id);
      if (followUp.status !== 'pending') {
        throw new ApiError(409, 'invalid_transition', 'That follow-up is no longer pending.');
      }
      const nowIso = new Date().toISOString();
      followUp.status = 'completed';
      followUp.completed_at = nowIso;
      followUp.updated_at = nowIso;
      const lead = state.leads.find((item) => item.id === followUp.lead_id);
      if (lead) {
        lead.last_contacted_at = nowIso;
        lead.last_activity_at = nowIso;
        lead.updated_at = nowIso;
        recomputeNextFollowUp(lead);
      }
      addActivity(followUp.lead_id, 'follow_up_completed', 'Follow-up completed', undefined, {
        follow_up_id: followUp.id,
      });
    },

    async cancel(id) {
      await latency();
      const followUp = findFollowUp(id);
      if (followUp.status !== 'pending') {
        throw new ApiError(409, 'invalid_transition', 'Only a pending follow-up can be cancelled.');
      }
      followUp.status = 'cancelled';
      followUp.updated_at = new Date().toISOString();
      const lead = state.leads.find((item) => item.id === followUp.lead_id);
      if (lead) recomputeNextFollowUp(lead);
      addActivity(followUp.lead_id, 'follow_up_cancelled', 'Follow-up cancelled', undefined, {
        follow_up_id: followUp.id,
      });
    },

    async reopen(id) {
      await latency();
      const followUp = findFollowUp(id);
      if (followUp.status !== 'completed') {
        throw new ApiError(409, 'invalid_transition', 'Only a completed follow-up can be reopened.');
      }
      const existing = state.followUps.find(
        (item) => item.lead_id === followUp.lead_id && item.status === 'pending',
      );
      if (existing) {
        throw new ApiError(409, 'duplicate_pending_follow_up', 'This lead already has a pending follow-up.');
      }
      followUp.status = 'pending';
      followUp.completed_at = null;
      followUp.updated_at = new Date().toISOString();
      const lead = state.leads.find((item) => item.id === followUp.lead_id);
      if (lead) recomputeNextFollowUp(lead);
      addActivity(followUp.lead_id, 'follow_up_scheduled', 'Follow-up reopened', undefined, {
        follow_up_id: followUp.id,
      });
    },
  },

  automations: {
    async list() {
      await latency();
      return structuredClone(state.automations);
    },
    async emailStatus() {
      await latency();
      return {
        enabled: false,
        provider: 'recorded_only',
      };
    },
    async update(id, input) {
      await latency();
      const automation = state.automations.find((item) => item.id === id);
      if (!automation) throw new ApiError(404, 'not_found', 'That automation does not exist.');
      if (input.config) {
        const nextConfig = { ...automation.config, ...input.config };
        const text = [nextConfig.subject_template, nextConfig.body_template]
          .filter((value): value is string => typeof value === 'string')
          .join(' ');
        for (const match of text.matchAll(/\{\{\s*([a-z_]+)\s*\}\}/g)) {
          if (!TEMPLATE_VARIABLES.includes(match[1])) {
            throw new ApiError(422, 'validation_error', `Template variable {{${match[1]}}} is not allowed.`, [
              { field: 'config', issue: `Remove or replace {{${match[1]}}}.` },
            ]);
          }
        }
        if ('inactive_days' in nextConfig) {
          const days = Number(nextConfig.inactive_days);
          if (!Number.isInteger(days) || days < 1 || days > 60) {
            throw new ApiError(422, 'validation_error', 'Inactive days must be a whole number from 1 to 60.', [
              { field: 'config', issue: 'Use a whole number from 1 to 60.' },
            ]);
          }
          nextConfig.inactive_days = days;
        }
        automation.config = nextConfig;
      }
      if (input.is_enabled !== undefined) automation.is_enabled = input.is_enabled;
      automation.updated_at = new Date().toISOString();
      return structuredClone(automation);
    },
    async runs(params = {}) {
      await latency();
      let items = [...state.runs];
      if (params.automation_id) items = items.filter((run) => run.automation_id === params.automation_id);
      if (params.status?.length) items = items.filter((run) => params.status!.includes(run.status));
      items = sortBy(items, (run) => run.created_at, 'desc');
      return paginate(items.map((run) => ({ ...run })), params.page, params.page_size ?? 10);
    },
    async notifications(params = {}) {
      await latency();
      const items = sortBy(state.notifications, (item) => item.created_at, 'desc');
      return paginate(items.map((item) => ({ ...item })), params.page, params.page_size ?? 10);
    },
  },

  dashboard: {
    async summary(days) {
      await latency();
      const to = endOfDay();
      const from = startOfDay(new Date(to.getTime() - (days - 1) * DAY));
      const active = activeLeads();
      const pending = state.followUps.filter((item) => item.status === 'pending');
      const converted = active.filter((lead) => lead.status === 'converted').length;
      return {
        total_leads: active.length,
        new_leads: state.leads.filter((lead) => {
          const created = new Date(lead.created_at);
          return created >= from && created <= to;
        }).length,
        follow_ups_due: pending.filter((item) => new Date(item.due_at) <= endOfDay()).length,
        follow_ups_overdue: pending.filter((item) => new Date(item.due_at) < startOfDay()).length,
        converted_leads: converted,
        conversion_rate: percent(converted, active.length),
        period: { from: dateKey(from), to: dateKey(to), days, timezone: state.organization.timezone },
      };
    },
    async trends(days) {
      await latency();
      const to = endOfDay();
      const from = startOfDay(new Date(to.getTime() - (days - 1) * DAY));
      const points: TrendPoint[] = [];
      for (let cursor = new Date(from); cursor <= to; cursor.setDate(cursor.getDate() + 1)) {
        const key = dateKey(cursor);
        const created = activeLeads().filter((lead) => dateKey(new Date(lead.created_at)) === key);
        points.push({
          date: key,
          created: created.length,
          converted: created.filter((lead) => lead.status === 'converted').length,
        });
      }
      return { points };
    },
    async sources(days) {
      await latency();
      const to = endOfDay();
      const from = startOfDay(new Date(to.getTime() - (days - 1) * DAY));
      return { items: computeSources(from, to) };
    },
    async upcomingFollowUps(limit = 5) {
      await latency();
      return sortBy(
        state.followUps.filter((item) => item.status === 'pending'),
        (item) => item.due_at,
        'asc',
      )
        .slice(0, Math.min(Math.max(limit, 1), 20))
        .map(decorateFollowUp);
    },
    async recentActivity(limit = 10) {
      await latency();
      return sortBy(state.activities, (item) => item.created_at, 'desc')
        .slice(0, Math.min(Math.max(limit, 1), 50))
        .map((item) => ({ ...item }));
    },
  },

  analytics: {
    async overview(dateRange) {
      await latency();
      const { from, to, fromKey, toKey } = range(dateRange.from, dateRange.to);
      const active = activeLeads();
      const created = leadsCreatedBetween(from, to);
      const convertedInPeriod = active.filter((lead) => {
        if (!lead.converted_at) return false;
        const at = new Date(lead.converted_at);
        return at >= from && at <= to;
      });
      const converted = active.filter((lead) => lead.status === 'converted').length;
      const firstFollowUps = new Map<string, number>();
      state.followUps.forEach((item) => {
        const time = new Date(item.created_at).getTime();
        const current = firstFollowUps.get(item.lead_id);
        if (!current || time < current) firstFollowUps.set(item.lead_id, time);
      });
      const gaps: number[] = [];
      created.forEach((lead) => {
        const first = firstFollowUps.get(lead.id);
        if (!first) return;
        const gap = (first - new Date(lead.created_at).getTime()) / HOUR;
        if (gap >= 0) gaps.push(gap);
      });
      const avg = gaps.length ? round1(gaps.reduce((sum, gap) => sum + gap, 0) / gaps.length) : null;
      const overview: AnalyticsOverview = {
        period: { from: fromKey, to: toKey, timezone: state.organization.timezone },
        total_leads: active.length,
        enquiries_in_period: created.length,
        converted_in_period: convertedInPeriod.length,
        conversion_rate_all_time: percent(converted, active.length),
        cohort_conversion_rate: percent(created.filter((lead) => lead.status === 'converted').length, created.length),
        follow_up_completion_rate: completionRate(from, to),
        avg_time_to_first_follow_up_hours: avg,
      };
      return overview;
    },
    async timeseries(dateRange, interval) {
      await latency();
      const { from, to } = range(dateRange.from, dateRange.to);
      return { interval, points: computeTrends(from, to, interval) };
    },
    async breakdown(dateRange, dimension: BreakdownDimension) {
      await latency();
      const { from, to } = range(dateRange.from, dateRange.to);
      let items: BreakdownItem[] = [];
      if (dimension === 'status') {
        const counts = new Map<LeadStatus, number>();
        state.leads.forEach((lead) => counts.set(lead.status, (counts.get(lead.status) ?? 0) + 1));
        const total = state.leads.length;
        items = [...counts.entries()].map(([status, count]) => ({
          key: status,
          label: LEAD_STATUS_LABELS[status],
          count,
          percent: percent(count, total),
        }));
        items.sort((a, b) => b.count - a.count);
      } else if (dimension === 'source') {
        items = computeSources(from, to).map((item) => ({
          key: item.source,
          label: LEAD_SOURCE_LABELS[item.source],
          count: item.count,
          percent: item.percent,
        }));
      } else {
        const created = leadsCreatedBetween(from, to);
        const counts = new Map<string, number>();
        created.forEach((lead) => {
          const key = lead.course_interest?.trim() || 'Unspecified';
          counts.set(key, (counts.get(key) ?? 0) + 1);
        });
        const sorted = [...counts.entries()].sort((a, b) => b[1] - a[1]);
        const top = sorted.slice(0, 8);
        const otherCount = sorted.slice(8).reduce((sum, [, count]) => sum + count, 0);
        items = top.map(([key, count]) => ({
          key,
          label: key,
          count,
          percent: percent(count, created.length),
        }));
        if (otherCount > 0) {
          items.push({
            key: 'other',
            label: 'Other',
            count: otherCount,
            percent: percent(otherCount, created.length),
          });
        }
      }
      return { dimension, items };
    },
    async followUps(dateRange) {
      await latency();
      const { from, to } = range(dateRange.from, dateRange.to);
      const dueInRange = state.followUps.filter((item) => {
        const due = new Date(item.due_at);
        return due >= from && due <= to;
      });
      const completed = dueInRange.filter((item) => item.status === 'completed').length;
      const cancelled = dueInRange.filter((item) => item.status === 'cancelled').length;
      const overdueOpen = state.followUps.filter(
        (item) => item.status === 'pending' && new Date(item.due_at) < startOfDay(),
      ).length;
      const pendingOpen = state.followUps.filter((item) => item.status === 'pending').length;
      const span = Math.round((to.getTime() - from.getTime()) / DAY);
      const interval = span > 62 ? 'week' : 'day';
      const points = bucketKeys(from, to, interval).map((bucket) => {
        const bucketEnd =
          interval === 'week'
            ? endOfDay(new Date(new Date(bucket).setDate(bucket.getDate() + 6)))
            : endOfDay(bucket);
        const scoped = state.followUps.filter((item) => {
          const due = new Date(item.due_at);
          return due >= bucket && due <= bucketEnd;
        });
        return {
          bucket_start: dateKey(bucket),
          completed: scoped.filter((item) => item.status === 'completed').length,
          overdue: scoped.filter(
            (item) => item.status === 'pending' && new Date(item.due_at) < startOfDay(),
          ).length,
        };
      });
      const analytics: FollowUpAnalytics = {
        completed,
        cancelled,
        overdue_open: overdueOpen,
        pending_open: pendingOpen,
        completion_rate: percent(completed, completed + cancelled + overdueOpen),
        points,
      };
      return analytics;
    },
  },

  ai: {
    async status() {
      await latency();
      return {
        enabled: false,
        provider: null,
        model: null,
        reason:
          'AI generation is disabled in this build. Set AI_ENABLED=true and configure a provider to enable it.',
        features: ['summary', 'insights', 'reply_draft', 'next_step'],
      };
    },
    async suggestions(leadId) {
      await latency();
      const items = state.suggestions.filter((item) => !leadId || item.lead_id === leadId);
      return paginate(
        sortBy(items, (item) => item.created_at, 'desc').map((item) => ({ ...item })),
        1,
        20,
      );
    },
    async generate() {
      await latency();
      throw new ApiError(503, 'ai_unavailable', 'AI is not configured for this workspace.');
    },
    async apply(id) {
      await latency();
      const suggestion = state.suggestions.find((item) => item.id === id);
      if (!suggestion) throw new ApiError(404, 'not_found', 'That suggestion no longer exists.');
      if (suggestion.status !== 'ready') {
        throw new ApiError(409, 'conflict', 'That suggestion has already been reviewed.');
      }
      const lead = state.leads.find((item) => item.id === suggestion.lead_id) ?? null;
      const content = suggestionContent(suggestion);
      if (
        suggestion.kind === 'summary' ||
        suggestion.kind === 'insights' ||
        suggestion.kind === 'reply_draft' ||
        suggestion.kind === 'next_step'
      ) {
        throw new ApiError(
          409,
          'automation_not_applicable',
          'This suggestion is reference only and cannot be applied to a lead.',
        );
      }
      if (!lead) throw new ApiError(404, 'not_found', 'The lead for that suggestion no longer exists.');

      if (suggestion.kind === 'categorization') {
        const course = typeof content.course_category === 'string' ? content.course_category : '';
        const priority = content.priority as LeadPriority;
        updateLeadRecord(lead, {
          ...(course ? { course_interest: course } : {}),
          ...(priority ? { priority } : {}),
        });
      } else if (suggestion.kind === 'priority') {
        const priority = content.priority as LeadPriority;
        if (priority) updateLeadRecord(lead, { priority });
      }
      suggestion.status = 'applied';
      addActivity(lead.id, 'ai_suggestion_applied', 'AI suggestion applied', undefined, {
        suggestion_id: suggestion.id,
        kind: suggestion.kind,
      });
      return { suggestion: { ...suggestion }, lead: { ...lead } };
    },
    async dismiss(id) {
      await latency();
      const suggestion = state.suggestions.find((item) => item.id === id);
      if (!suggestion) throw new ApiError(404, 'not_found', 'That suggestion no longer exists.');
      if (suggestion.status !== 'ready') {
        throw new ApiError(409, 'conflict', 'That suggestion has already been reviewed.');
      }
      suggestion.status = 'dismissed';
    },
  },

  publicForm: {
    async get(formKey) {
      await latency();
      if (formKey !== state.organization.public_form_key) {
        throw new ApiError(404, 'not_found', 'That enquiry form does not exist.');
      }
      const info: PublicFormInfo = {
        organization: { display_name: state.organization.display_name },
        course_suggestions: ['JEE', 'NEET', 'IELTS', 'Foundation', 'CUET', 'SAT', 'General enquiry'],
        intro: 'Tell us what you are preparing for and a counsellor will call you back within one working day.',
      };
      return info;
    },
    async submit(formKey, input) {
      await latency();
      if (formKey !== state.organization.public_form_key) {
        throw new ApiError(404, 'not_found', 'That enquiry form does not exist.');
      }
      if (input.honeypot?.trim()) {
        return {
          reference: 'LF-000000',
          received_at: new Date().toISOString(),
          duplicate: false,
        };
      }
      const recent = state.enquiries.filter(
        (item) => Date.now() - new Date(item.at).getTime() < HOUR,
      );
      if (recent.length >= 5) {
        throw new ApiError(429, 'rate_limited', 'Too many enquiries from this connection. Try again later.');
      }
      if (!input.name.trim()) {
        throw new ApiError(422, 'validation_error', 'Enter your name.', [
          { field: 'name', issue: 'Enter your name.' },
        ]);
      }
      if (!input.email && !input.phone) {
        throw new ApiError(422, 'validation_error', 'Add an email address or a phone number.', [
          { field: 'email', issue: 'Add an email address or a phone number.' },
        ]);
      }
      if (input.message && input.message.length > 2000) {
        throw new ApiError(422, 'validation_error', 'The message must be 2,000 characters or fewer.');
      }
      const receivedAt = new Date().toISOString();
      const duplicate = duplicateLead(input.email, input.phone);
      if (duplicate) {
        duplicate.enquiry_count += 1;
        duplicate.last_activity_at = receivedAt;
        duplicate.updated_at = receivedAt;
        addActivity(
          duplicate.id,
          'duplicate_enquiry',
          'Returning enquiry added to the existing lead',
          { type: 'system', label: 'Public enquiry form' },
          { message: input.message ?? null },
        );
      } else {
        const owner = ownerFor(DEMO_OWNERS[0].id);
        const lead: Lead = {
          id: nextId('b'),
          name: input.name.trim(),
          email: input.email?.trim() || null,
          phone: input.phone?.trim() || null,
          course_interest: input.course_interest?.trim() || null,
          preferred_contact_method: input.preferred_contact_method ?? null,
          message: input.message?.trim() || null,
          source: 'website_form',
          status: 'new',
          priority: 'high',
          owner_id: owner.id,
          owner_name: owner.name,
          enquiry_count: 1,
          next_follow_up_at: null,
          last_contacted_at: null,
          last_activity_at: receivedAt,
          converted_at: null,
          created_at: receivedAt,
          updated_at: receivedAt,
        };
        state.leads.unshift(lead);
        addActivity(
          lead.id,
          'lead_created',
          'Enquiry received from the public form',
          { type: 'system', label: 'Public enquiry form' },
          { source: 'website_form' },
        );
      }
      state.enquiries.push({
        email: input.email?.trim().toLowerCase() ?? null,
        phone: input.phone?.replace(/[^\d]/g, '') ?? null,
        at: receivedAt,
      });
      return {
        reference: `LF-${(104_729 + state.enquiries.length * 7919)
          .toString(36)
          .toUpperCase()
          .padStart(6, '0')
          .slice(-6)}`,
        received_at: receivedAt,
        duplicate: Boolean(duplicate),
      };
    },
  },

  demo: {
    async reset() {
      await latency();
      state = buildSeed();
      const result: DemoResetResult = {
        leads: activeLeads().length,
        follow_ups: state.followUps.length,
        activities: state.activities.length,
        reset_at: new Date().toISOString(),
      };
      return result;
    },
  },
};

export { DEMO_FORM_KEY, DEMO_ORGANIZATION };
