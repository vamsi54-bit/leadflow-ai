import type {
  Activity,
  AISuggestion,
  Automation,
  AutomationRun,
  FollowUp,
  Lead,
  LeadPriority,
  LeadSource,
  LeadStatus,
  Note,
  Notification,
  Organization,
  User,
} from '@/types/api';

export const DEMO_FORM_KEY = 'verma-academy-demo';

const HOUR = 3_600_000;
const DAY = 86_400_000;

const FIRST_NAMES = [
  'Aarav', 'Ananya', 'Aditya', 'Diya', 'Ishaan', 'Kabir', 'Riya', 'Sara', 'Arjun', 'Meera',
  'Rohan', 'Anika', 'Krish', 'Nisha', 'Rahul', 'Sneha', 'Vikram', 'Pooja', 'Farhan', 'Aisha',
  'Karan', 'Tanvi', 'Dev', 'Ishita', 'Manav', 'Neha', 'Rishabh', 'Shreya', 'Yash', 'Aditi',
  'Siddharth', 'Kavya', 'Harsh', 'Nandini', 'Pranav', 'Ritika', 'Sameer', 'Tara', 'Utkarsh',
  'Vedika', 'Zoya', 'Aarohi', 'Dhruv', 'Ira', 'Naveen', 'Rehan', 'Saanvi', 'Varun', 'Myra',
  'Ayaan',
];

const LAST_NAMES = [
  'Sharma', 'Verma', 'Patel', 'Rao', 'Nair', 'Iyer', 'Menon', 'Gupta', 'Agarwal', 'Singh',
  'Kulkarni', 'Desai', 'Banerjee', 'Mukherjee', 'Chatterjee', 'Reddy', 'Naidu', 'Khan', 'Sheikh',
  'Joseph', 'Thomas', 'Das', 'Mishra', 'Pandey', 'Yadav', 'Joshi', 'Kapoor', 'Malhotra', 'Bansal',
  'Saxena',
];

const COURSES = [
  'JEE Advanced',
  'JEE Main',
  'NEET UG',
  'Foundation (Class 9–10)',
  'CBSE Class 12',
  'CUET UG',
  'IELTS',
  'SAT',
  'Dropper batch — NEET',
  'Crash course — JEE',
  'General enquiry',
];

const MESSAGES = [
  'Looking for weekend batches starting January.',
  'Please share the fee structure and batch timings.',
  'My daughter is in Class 10 and needs foundation coaching.',
  'Can I attend a demo class this week?',
  'We are relocating to the city next month. Do you offer online classes?',
  'Interested in the dropper batch. What is the daily schedule?',
  'A friend recommended your institute. Please call after 6 pm.',
  'Need details about the scholarship test and fee waiver.',
  null,
];

const NOTE_BODIES = [
  'Called the parent. They will confirm the batch after the school exams end.',
  'Shared the fee structure over WhatsApp. Waiting for a reply.',
  'Demo class attended on Saturday. Student liked the physics faculty.',
  'Asked about transport and hostel facilities. Follow up with the front desk.',
  'Parent prefers evening batches; none currently open for this course.',
  'Requested a callback next week — travelling until then.',
  'Fee negotiation: offered the early-bird discount, valid until the 20th.',
  'Student is comparing two institutes. Emphasised small batch size.',
  'Sibling already studies here; confirmed a referral discount is applicable.',
  'Not reachable on the listed number. Try the alternate number tomorrow.',
];

const SOURCES: LeadSource[] = [
  'website_form', 'website_form', 'website_form', 'website_form',
  'phone', 'phone', 'walk_in', 'referral', 'referral', 'whatsapp', 'social', 'event', 'other',
];

const PRIORITIES: LeadPriority[] = ['low', 'medium', 'high', 'urgent'];

function iso(date: Date): string {
  return date.toISOString();
}

/** Deterministic PRNG so the demo distribution is stable for a given seed. */
function rng(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4_294_967_296;
  };
}

function shuffle<T>(input: T[], random: () => number): T[] {
  const items = [...input];
  for (let i = items.length - 1; i > 0; i -= 1) {
    const j = Math.floor(random() * (i + 1));
    [items[i], items[j]] = [items[j], items[i]];
  }
  return items;
}

function repeat<T>(value: T, count: number): T[] {
  return Array.from({ length: count }, () => value);
}

function phoneFor(index: number): string {
  const suffix = String(10_000_000 + index * 137).slice(-8);
  return `+9198${suffix}`;
}

export const DEMO_ORGANIZATION: Organization = {
  id: 'c1d2e3f4-0000-4000-8000-000000000001',
  name: 'Verma Academy',
  display_name: 'Verma Academy',
  slug: 'verma-academy',
  timezone: 'Asia/Kolkata',
  notify_email: 'owner@verma.example',
  public_form_key: DEMO_FORM_KEY,
  is_demo: true,
};

export const DEMO_OWNERS = [
  {
    id: 'c1d2e3f4-0000-4000-8000-000000000002',
    name: 'Demo Owner',
    email: 'demo@leadflow.test',
    role: 'owner' as const,
  },
  {
    id: 'c1d2e3f4-0000-4000-8000-000000000003',
    name: 'Priya Menon',
    email: 'priya@verma.example',
    role: 'member' as const,
  },
  {
    id: 'c1d2e3f4-0000-4000-8000-000000000004',
    name: 'Arjun Iyer',
    email: 'arjun@verma.example',
    role: 'member' as const,
  },
];

export function buildUser(): User {
  return {
    ...DEMO_OWNERS[0],
    organization: DEMO_ORGANIZATION,
    last_login_at: iso(new Date(Date.now() - 2 * HOUR)),
  };
}

export type SeedData = {
  organization: Organization;
  user: User;
  owners: typeof DEMO_OWNERS;
  leads: Lead[];
  notes: Note[];
  followUps: FollowUp[];
  activities: Activity[];
  automations: Automation[];
  runs: AutomationRun[];
  notifications: Notification[];
  suggestions: AISuggestion[];
  enquiries: Array<{ email: string | null; phone: string | null; at: string }>;
};

/**
 * Builds the demo workspace. The distribution is fixed by construction:
 * 248 active leads, 42 created in the last seven days, 67 converted (27.0%),
 * and 18 pending follow-ups due today or earlier, four of them overdue.
 */
export function buildSeed(): SeedData {
  const random = rng(20_261_207);
  const now = new Date();
  now.setSeconds(0, 0);
  now.setMilliseconds(0);
  const startOfToday = new Date(now);
  startOfToday.setHours(0, 0, 0, 0);

  const at = (dayOffset: number, hour: number, minute = 0): Date => {
    const date = new Date(startOfToday);
    date.setDate(date.getDate() + dayOffset);
    date.setHours(hour, minute, 0, 0);
    return date;
  };

  const createdHoursAgo = (index: number): Date => {
    if (index < 42) {
      const daysAgo = index % 7;
      const dayStart = new Date(startOfToday);
      dayStart.setDate(dayStart.getDate() - daysAgo);
      const earliest = new Date(dayStart.getTime() + 30 * 60_000);
      const target = new Date(now.getTime() - daysAgo * DAY - (2 + (index % 9)) * HOUR);
      // Keep every "recent" lead inside its seven-day window even near midnight.
      return new Date(Math.min(Math.max(target.getTime(), earliest.getTime()), now.getTime() - HOUR));
    }
    const daysAgo = 7 + ((index - 42) % 113);
    const hours = 1 + (index % 11);
    return new Date(now.getTime() - daysAgo * DAY - hours * HOUR);
  };

  const leads: Lead[] = [];
  const recentStatusLabels = shuffle(
    [
      ...repeat<LeadStatus>('new', 26),
      ...repeat<LeadStatus>('contacted', 10),
      ...repeat<LeadStatus>('qualified', 4),
      ...repeat<LeadStatus>('converted', 2),
    ],
    random,
  );
  const olderStatusLabels = shuffle(
    [
      ...repeat<LeadStatus>('new', 29),
      ...repeat<LeadStatus>('contacted', 58),
      ...repeat<LeadStatus>('qualified', 36),
      ...repeat<LeadStatus>('converted', 65),
      ...repeat<LeadStatus>('lost', 18),
    ],
    random,
  );

  const priorityFor = (status: LeadStatus, index: number): LeadPriority => {
    if (status === 'new') return PRIORITIES[[3, 2, 2, 1][index % 4]];
    if (status === 'qualified') return index % 3 === 0 ? 'urgent' : 'high';
    if (status === 'converted') return index % 4 === 0 ? 'medium' : 'low';
    if (status === 'lost') return 'low';
    if (status === 'archived') return 'medium';
    return index % 5 === 0 ? 'high' : 'medium';
  };

  for (let index = 0; index < 248; index += 1) {
    const first = FIRST_NAMES[(index * 7 + 3) % FIRST_NAMES.length];
    const last = LAST_NAMES[(index * 11 + 5) % LAST_NAMES.length];
    const status = index < 42 ? recentStatusLabels[index] : olderStatusLabels[index - 42];
    const createdAt = createdHoursAgo(index);
    const owner = DEMO_OWNERS[index % 3];
    const course = COURSES[(index * 5) % COURSES.length];
    const source = SOURCES[(index * 3) % SOURCES.length];
    const contactedAt =
      status === 'new'
        ? null
        : iso(new Date(Math.min(now.getTime(), createdAt.getTime() + (1 + (index % 4)) * DAY)));
    const convertedAt =
      status === 'converted'
        ? iso(new Date(Math.min(now.getTime(), createdAt.getTime() + 1.5 * DAY)))
        : null;
    const lastActivity = new Date(
      Math.min(now.getTime(), createdAt.getTime() + (index % 40) * HOUR + HOUR),
    );

    leads.push({
      id: `b0c1d2e3-0000-4000-8000-${String(index + 1).padStart(12, '0')}`,
      name: `${first} ${last}`,
      email: `${first.toLowerCase()}.${last.toLowerCase()}${index + 1}@example.com`,
      phone: phoneFor(index),
      course_interest: course,
      preferred_contact_method: (['whatsapp', 'whatsapp', 'phone', 'email', 'sms'] as const)[index % 5],
      message: MESSAGES[index % MESSAGES.length],
      source,
      status,
      priority: priorityFor(status, index),
      owner_id: owner.id,
      owner_name: owner.name,
      enquiry_count: index % 11 === 0 ? 2 : 1,
      next_follow_up_at: null,
      last_contacted_at: contactedAt,
      last_activity_at: iso(lastActivity),
      converted_at: convertedAt,
      created_at: iso(createdAt),
      updated_at: iso(lastActivity),
    });
  }

  for (let index = 0; index < 6; index += 1) {
    const first = FIRST_NAMES[(index * 13 + 8) % FIRST_NAMES.length];
    const last = LAST_NAMES[(index * 17 + 2) % LAST_NAMES.length];
    const createdAt = new Date(now.getTime() - (20 + index * 5) * DAY);
    leads.push({
      id: `b0c1d2e3-0000-4000-8000-${String(900 + index).padStart(12, '0')}`,
      name: `${first} ${last}`,
      email: `${first.toLowerCase()}.${last.toLowerCase()}.archived${index}@example.com`,
      phone: phoneFor(900 + index),
      course_interest: COURSES[index % COURSES.length],
      preferred_contact_method: 'phone',
      message: MESSAGES[index % MESSAGES.length],
      source: 'phone',
      status: 'archived',
      priority: 'low',
      owner_id: DEMO_OWNERS[index % 3].id,
      owner_name: DEMO_OWNERS[index % 3].name,
      enquiry_count: 1,
      next_follow_up_at: null,
      last_contacted_at: iso(createdAt),
      last_activity_at: iso(new Date(createdAt.getTime() + DAY)),
      converted_at: null,
      created_at: iso(createdAt),
      updated_at: iso(new Date(createdAt.getTime() + DAY)),
    });
  }

  const notes: Note[] = [];
  const noteLeads = leads.filter((lead, index) => lead.status !== 'archived' && index % 3 !== 1);
  noteLeads.forEach((lead, index) => {
    const createdAt = new Date(
      Math.min(now.getTime() - 2 * HOUR, new Date(lead.created_at).getTime() + (1 + (index % 5)) * DAY),
    );
    const author = index % 4 === 0 ? DEMO_OWNERS[1] : index % 7 === 0 ? DEMO_OWNERS[2] : DEMO_OWNERS[0];
    notes.push({
      id: `n0000000-0000-4000-8000-${String(index + 1).padStart(12, '0')}`,
      lead_id: lead.id,
      author_name: author.name,
      body: NOTE_BODIES[index % NOTE_BODIES.length],
      created_at: iso(createdAt),
      updated_at: iso(createdAt),
    });
    if (index % 5 === 0) {
      const second = new Date(Math.min(now.getTime() - HOUR, createdAt.getTime() + DAY));
      notes.push({
        id: `n0000000-0000-4000-8000-${String(5000 + index).padStart(12, '0')}`,
        lead_id: lead.id,
        author_name: author.name,
        body: NOTE_BODIES[(index + 3) % NOTE_BODIES.length],
        created_at: iso(second),
        updated_at: iso(second),
      });
    }
  });

  const followUps: FollowUp[] = [];
  const pendingLeads = leads.filter((lead) =>
    ['contacted', 'qualified', 'converted'].includes(lead.status),
  );
  const usedPending = new Set<string>();

  const addFollowUp = (
    lead: Lead,
    dueAt: Date,
    status: FollowUp['status'],
    index: number,
    notesText: string | null,
  ) => {
    const createdAt = new Date(dueAt.getTime() - 2 * DAY);
    const completedAt =
      status === 'completed' ? new Date(dueAt.getTime() + (1 + (index % 3)) * HOUR) : null;
    followUps.push({
      id: `f0000000-0000-4000-8000-${String(index + 1).padStart(12, '0')}`,
      lead_id: lead.id,
      lead_name: lead.name,
      assigned_to: lead.owner_id,
      assigned_to_name: lead.owner_name,
      notes: notesText,
      due_at: iso(dueAt),
      status,
      is_overdue: false,
      completed_at: completedAt ? iso(completedAt) : null,
      created_at: iso(createdAt),
      updated_at: iso(completedAt ?? createdAt),
    });
  };

  // 4 overdue, 14 due later today, 40 upcoming: 18 due today-or-earlier.
  const pendingDueDates: Date[] = [];
  for (let i = 0; i < 4; i += 1) pendingDueDates.push(at(-(i + 1), 11, 30));
  for (let i = 0; i < 14; i += 1) pendingDueDates.push(at(0, 9 + i, 15));
  for (let i = 0; i < 40; i += 1) {
    pendingDueDates.push(at(1 + (i % 18), i % 2 === 0 ? 10 : 16, 30));
  }

  let cursor = 0;
  pendingDueDates.forEach((dueAt, index) => {
    let lead = pendingLeads[cursor % pendingLeads.length];
    while (usedPending.has(lead.id)) {
      cursor += 1;
      lead = pendingLeads[cursor % pendingLeads.length];
    }
    usedPending.add(lead.id);
    cursor += 1;
    addFollowUp(
      lead,
      dueAt,
      'pending',
      index,
      [
        'Call about the fee structure.',
        'Confirm the demo class slot.',
        'Ask whether the parent compared other institutes.',
        'Share the batch timetable and transport details.',
        'Follow up after the scholarship test result.',
      ][index % 5],
    );
  });

  // Keep past history on leads without an open follow-up so the seeded
  // "Reopen" action has a valid path; the API still rejects duplicates.
  const historyLeads = leads.filter(
    (lead) => lead.status !== 'new' && !usedPending.has(lead.id),
  );
  for (let i = 0; i < 262; i += 1) {
    const lead = historyLeads[i % historyLeads.length];
    const dueAt = at(-(1 + (i % 70)), 11, (i % 4) * 15);
    addFollowUp(
      lead,
      dueAt,
      i < 240 ? 'completed' : 'cancelled',
      100 + i,
      i % 6 === 0 ? 'Reviewed the course options with the parent.' : 'Follow-up call.',
    );
  }

  const pendingByLead = new Map<string, string>();
  followUps
    .filter((item) => item.status === 'pending')
    .forEach((item) => {
      const current = pendingByLead.get(item.lead_id);
      if (!current || item.due_at < current) pendingByLead.set(item.lead_id, item.due_at);
    });
  leads.forEach((lead) => {
    lead.next_follow_up_at = pendingByLead.get(lead.id) ?? null;
  });

  const automations: Automation[] = [
    {
      id: 'f4a5b6c7-0000-4000-8000-000000000001',
      key: 'new_lead_acknowledgement',
      name: 'Acknowledge new enquiries',
      description: 'Emails a confirmation as soon as an enquiry arrives, so nobody waits silently.',
      trigger: 'lead_created',
      action_type: 'send_email',
      config: {
        subject_template: 'We received your enquiry at Verma Academy',
        body_template:
          'Hi {{lead_name}}, thank you for your interest in {{course_interest}}. A counsellor will call you within one working day. — Verma Academy',
      },
      is_enabled: true,
      last_run: null,
      runs_last_24h: { succeeded: 0, failed: 0, skipped: 0 },
      updated_at: iso(new Date(now.getTime() - 12 * DAY)),
    },
    {
      id: 'f4a5b6c7-0000-4000-8000-000000000002',
      key: 'owner_new_lead_alert',
      name: 'Alert the owner about a new enquiry',
      description: 'Sends the workspace owner a short summary with the source and course interest.',
      trigger: 'lead_created',
      action_type: 'send_email',
      config: {
        subject_template: 'New enquiry: {{lead_name}}',
        body_template:
          '{{lead_name}} enquired about {{course_interest}} via {{source}}. Reach them on {{lead_phone}}.',
      },
      is_enabled: true,
      last_run: null,
      runs_last_24h: { succeeded: 0, failed: 0, skipped: 0 },
      updated_at: iso(new Date(now.getTime() - 12 * DAY)),
    },
    {
      id: 'f4a5b6c7-0000-4000-8000-000000000003',
      key: 'follow_up_reminder',
      name: 'Remind the owner about due follow-ups',
      description: 'Sends a reminder when a scheduled follow-up becomes due.',
      trigger: 'follow_up_due',
      action_type: 'send_email',
      config: {
        subject_template: 'Follow-up due: {{lead_name}}',
        body_template:
          'Your follow-up with {{lead_name}} is due {{follow_up_due_at}}. Notes: {{follow_up_notes}}',
      },
      is_enabled: true,
      last_run: null,
      runs_last_24h: { succeeded: 0, failed: 0, skipped: 0 },
      updated_at: iso(new Date(now.getTime() - 9 * DAY)),
    },
    {
      id: 'f4a5b6c7-0000-4000-8000-000000000004',
      key: 'inactive_lead_detection',
      name: 'Revive inactive leads',
      description: 'Creates a follow-up when a lead has had no contact for the configured number of days.',
      trigger: 'lead_inactive',
      action_type: 'create_follow_up',
      config: {
        inactive_days: 7,
        follow_up_notes: 'Re-engage: no contact for {{inactive_days}} days.',
      },
      is_enabled: false,
      last_run: null,
      runs_last_24h: { succeeded: 0, failed: 0, skipped: 0 },
      updated_at: iso(new Date(now.getTime() - 20 * DAY)),
    },
    {
      id: 'f4a5b6c7-0000-4000-8000-000000000005',
      key: 'status_change_notification',
      name: 'Notify when a lead is qualified or converted',
      description: 'Sends a short update when a lead reaches a milestone status.',
      trigger: 'lead_status_changed',
      action_type: 'send_email',
      config: {
        subject_template: '{{lead_name}} moved to {{status}}',
        body_template: '{{lead_name}} is now {{status}}. Open the lead to review the next step.',
        notify_on: ['qualified', 'converted'],
      },
      is_enabled: true,
      last_run: null,
      runs_last_24h: { succeeded: 0, failed: 0, skipped: 0 },
      updated_at: iso(new Date(now.getTime() - 4 * DAY)),
    },
  ];

  const runs: AutomationRun[] = [];
  const notifications: Notification[] = [];
  const emailAutomations = automations.filter((automation) => automation.action_type === 'send_email');
  const skipReasons = ['rule_disabled', 'recipient_missing', 'lead_archived'];
  for (let i = 0; i < 79; i += 1) {
    const automation = i % 9 === 8 ? automations[3] : emailAutomations[i % emailAutomations.length];
    const lead = leads[(i * 7 + 3) % leads.length];
    const startedAt = new Date(now.getTime() - (i * 95 + 20) * 60_000);
    const status: AutomationRun['status'] =
      i % 15 === 3 ? 'failed' : i % 7 === 3 ? 'skipped' : 'succeeded';
    const finishedAt = new Date(startedAt.getTime() + (1 + (i % 3)) * 60_000);
    const skipReason = status === 'skipped' ? skipReasons[i % skipReasons.length] : null;
    const errorCode = status === 'failed' ? (i % 2 === 0 ? 'template_invalid' : 'provider_timeout') : null;
    const run: AutomationRun = {
      id: `a0000000-0000-4000-8000-${String(i + 1).padStart(12, '0')}`,
      automation_id: automation.id,
      automation_name: automation.name,
      lead_id: lead.id,
      lead_name: lead.name,
      trigger: automation.trigger,
      status,
      attempt_count: status === 'failed' ? 3 : 1,
      skip_reason: skipReason,
      error_code: errorCode,
      error_message:
        status === 'failed'
          ? errorCode === 'template_invalid'
            ? 'The message template refers to a variable that is not allowed for this workflow.'
            : 'The email provider did not respond within the timeout.'
          : null,
      started_at: iso(startedAt),
      finished_at: finishedAt ? iso(finishedAt) : null,
      created_at: iso(startedAt),
    };
    runs.push(run);

    if (status === 'succeeded' && automation.action_type === 'send_email') {
      notifications.push({
        id: `b0000000-0000-4000-8000-${String(i + 1).padStart(12, '0')}`,
        lead_id: lead.id,
        automation_run_id: run.id,
        channel: 'email',
        recipient: lead.email ?? DEMO_ORGANIZATION.notify_email ?? 'owner@verma.example',
        subject:
          automation.key === 'new_lead_acknowledgement'
            ? 'We received your enquiry at Verma Academy'
            : `Update on ${lead.name}`,
        status: 'logged',
        provider: null,
        error_message: null,
        sent_at: null,
        created_at: iso(new Date(startedAt.getTime() + 60_000)),
      });
    }
  }

  automations.forEach((automation) => {
    const scoped = runs.filter((run) => run.automation_id === automation.id);
    const latest = scoped.sort((a, b) => b.started_at.localeCompare(a.started_at))[0];
    automation.last_run = latest ? { status: latest.status, at: latest.started_at } : null;
    const recent = scoped.filter(
      (run) => new Date(run.started_at).getTime() >= now.getTime() - DAY,
    );
    automation.runs_last_24h = {
      succeeded: recent.filter((run) => run.status === 'succeeded').length,
      failed: recent.filter((run) => run.status === 'failed').length,
      skipped: recent.filter((run) => run.status === 'skipped').length,
    };
  });

  const suggestionLeads = [leads[5], leads[12], leads[61]];
  const suggestions: AISuggestion[] = [
    {
      id: 'c7d8e9f0-0000-4000-8000-000000000001',
      lead_id: suggestionLeads[0].id,
      lead_name: suggestionLeads[0].name,
      kind: 'summary',
      status: 'ready',
      provider: 'demo-fixture',
      model: 'seeded-example',
      content: {
        summary: `${suggestionLeads[0].name} is comparing ${suggestionLeads[0].course_interest} batches and has asked about fees twice. Contact has been by phone; the parent prefers an evening call.`,
        key_points: [
          'Fee structure requested in the first call',
          'Interested in a weekend batch starting in January',
          'Callback requested after 6 pm',
        ],
        next_step: 'Call after 6 pm with the weekend batch timetable and the early-bird fee.',
      },
      latency_ms: 0,
      cached: true,
      disclaimer: 'Sample suggestion stored in the demo workspace. Review before acting.',
      created_at: iso(new Date(now.getTime() - 5 * HOUR)),
    },
    {
      id: 'c7d8e9f0-0000-4000-8000-000000000002',
      lead_id: suggestionLeads[1].id,
      lead_name: suggestionLeads[1].name,
      kind: 'reply_draft',
      status: 'ready',
      provider: 'demo-fixture',
      model: 'seeded-example',
      content: {
        subject: 'Your enquiry about the NEET dropper batch',
        body: `Hi ${suggestionLeads[1].name.split(' ')[0]}, thank you for asking about the NEET dropper batch. Our next batch starts on the 5th, with classes from 8 am to 1 pm and a weekly test on Saturday. Would a call tomorrow at 5 pm work to walk you through the schedule and fees?`,
        tone: 'professional',
      },
      latency_ms: 0,
      cached: true,
      disclaimer: 'Sample suggestion stored in the demo workspace. Review before acting.',
      created_at: iso(new Date(now.getTime() - 2 * DAY)),
    },
    {
      id: 'c7d8e9f0-0000-4000-8000-000000000003',
      lead_id: suggestionLeads[2].id,
      lead_name: suggestionLeads[2].name,
      kind: 'categorization',
      status: 'ready',
      provider: 'demo-fixture',
      model: 'seeded-example',
      content: {
        course_category: 'JEE',
        priority: 'high',
        confidence: 0.81,
        rationale: 'The message names JEE Advanced and asks about the next batch.',
      },
      latency_ms: 0,
      cached: true,
      disclaimer: 'Sample suggestion stored in the demo workspace. Review before acting.',
      created_at: iso(new Date(now.getTime() - 8 * HOUR)),
    },
  ];

  const activities: Activity[] = [];
  let activityId = 1;
  const addActivity = (
    lead: Lead,
    type: Activity['type'],
    summary: string,
    createdAt: Date,
    actor: Activity['actor'] = { type: 'user', user_id: DEMO_OWNERS[0].id, label: 'Demo Owner' },
    metadata: Record<string, unknown> | null = null,
  ) => {
    activities.push({
      id: `e0000000-0000-4000-8000-${String(activityId).padStart(12, '0')}`,
      lead_id: lead.id,
      actor,
      type,
      summary,
      metadata,
      created_at: iso(createdAt),
    });
    activityId += 1;
  };

  const leadById = new Map(leads.map((lead) => [lead.id, lead]));

  leads.forEach((lead) => {
    addActivity(
      lead,
      'lead_created',
      `Enquiry received via ${lead.source.replace('_', ' ')}`,
      new Date(lead.created_at),
      { type: 'system', label: 'LeadFlow' },
      { source: lead.source },
    );
    if (lead.status !== 'new' && lead.status !== 'archived') {
      addActivity(
        lead,
        'status_changed',
        `Status changed from New to ${lead.status[0].toUpperCase()}${lead.status.slice(1)}`,
        new Date(lead.last_contacted_at ?? lead.created_at),
        undefined,
        { from: 'new', to: lead.status },
      );
    }
    if (lead.status === 'archived') {
      addActivity(
        lead,
        'lead_archived',
        'Lead archived',
        new Date(lead.updated_at),
        undefined,
      );
    }
  });

  notes.forEach((note) => {
    const lead = leadById.get(note.lead_id);
    if (!lead) return;
    const author = DEMO_OWNERS.find((owner) => owner.name === note.author_name) ?? DEMO_OWNERS[0];
    addActivity(
      lead,
      'note_added',
      'Note added',
      new Date(note.created_at),
      { type: 'user', user_id: author.id, label: author.name },
      { note_id: note.id },
    );
  });

  followUps.forEach((followUp) => {
    const lead = leadById.get(followUp.lead_id);
    if (!lead) return;
    addActivity(
      lead,
      'follow_up_scheduled',
      'Follow-up scheduled',
      new Date(followUp.created_at),
      { type: 'user', user_id: lead.owner_id, label: lead.owner_name ?? 'Unassigned' },
      { follow_up_id: followUp.id, due_at: followUp.due_at },
    );
    if (followUp.status === 'completed' && followUp.completed_at) {
      addActivity(
        lead,
        'follow_up_completed',
        'Follow-up completed',
        new Date(followUp.completed_at),
        { type: 'user', user_id: lead.owner_id, label: lead.owner_name ?? 'Unassigned' },
        { follow_up_id: followUp.id },
      );
    }
  });

  suggestions.forEach((suggestion) => {
    const lead = leadById.get(suggestion.lead_id);
    if (!lead) return;
    addActivity(
      lead,
      'ai_suggestion_generated',
      'Sample AI suggestion stored',
      new Date(suggestion.created_at),
      { type: 'ai', label: 'Demo fixture' },
      { suggestion_id: suggestion.id, kind: suggestion.kind },
    );
  });

  runs.slice(0, 25).forEach((run) => {
    const lead = run.lead_id ? leadById.get(run.lead_id) : null;
    if (!lead) return;
    addActivity(
      lead,
      'automation_run',
      `${run.automation_name} ${run.status}`,
      new Date(run.started_at),
      { type: 'automation', label: run.automation_name },
      { run_id: run.id, status: run.status },
    );
  });

  activities.sort((a, b) => b.created_at.localeCompare(a.created_at));

  return {
    organization: DEMO_ORGANIZATION,
    user: buildUser(),
    owners: DEMO_OWNERS,
    leads,
    notes,
    followUps,
    activities,
    automations,
    runs,
    notifications,
    suggestions,
    enquiries: [],
  };
}
