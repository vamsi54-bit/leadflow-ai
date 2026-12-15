import type {
  AIGenerationKind,
  AISuggestionKind,
  AISuggestionStatus,
  ContactMethod,
  FollowUpStatus,
  LeadPriority,
  LeadSource,
  LeadStatus,
  NotificationStatus,
  RunStatus,
} from '@/types/api';

export const LEAD_STATUS_LABELS: Record<LeadStatus, string> = {
  new: 'New',
  contacted: 'Contacted',
  qualified: 'Qualified',
  converted: 'Converted',
  lost: 'Lost',
  archived: 'Archived',
};

export const LEAD_STATUS_OPTIONS = (Object.keys(LEAD_STATUS_LABELS) as LeadStatus[]).map(
  (value) => ({ value, label: LEAD_STATUS_LABELS[value] }),
);

export const LEAD_PRIORITY_LABELS: Record<LeadPriority, string> = {
  low: 'Low',
  medium: 'Medium',
  high: 'High',
  urgent: 'Urgent',
};

export const LEAD_PRIORITY_OPTIONS = (Object.keys(LEAD_PRIORITY_LABELS) as LeadPriority[]).map(
  (value) => ({ value, label: LEAD_PRIORITY_LABELS[value] }),
);

export const LEAD_PRIORITY_RANK: Record<LeadPriority, number> = {
  low: 0,
  medium: 1,
  high: 2,
  urgent: 3,
};

/**
 * The status machine from docs/API_SPECIFICATION.md. The mock adapter enforces
 * it, and forms only offer reachable states so a 409 should be rare.
 */
export const LEAD_TRANSITIONS: Record<LeadStatus, LeadStatus[]> = {
  new: ['contacted', 'lost', 'archived'],
  contacted: ['qualified', 'lost', 'archived'],
  qualified: ['converted', 'lost', 'archived'],
  converted: ['contacted', 'archived'],
  lost: ['contacted', 'archived'],
  archived: ['new', 'contacted', 'qualified', 'converted', 'lost'],
};

export const LEAD_SOURCE_LABELS: Record<LeadSource, string> = {
  website_form: 'Website form',
  referral: 'Referral',
  walk_in: 'Walk-in',
  phone: 'Phone',
  whatsapp: 'WhatsApp',
  social: 'Social',
  event: 'Event',
  other: 'Other',
};

export const LEAD_SOURCE_OPTIONS = (Object.keys(LEAD_SOURCE_LABELS) as LeadSource[]).map(
  (value) => ({ value, label: LEAD_SOURCE_LABELS[value] }),
);

export const CONTACT_METHOD_LABELS: Record<ContactMethod, string> = {
  email: 'Email',
  phone: 'Phone call',
  whatsapp: 'WhatsApp',
  sms: 'SMS',
};

export const CONTACT_METHOD_OPTIONS = (Object.keys(CONTACT_METHOD_LABELS) as ContactMethod[]).map(
  (value) => ({ value, label: CONTACT_METHOD_LABELS[value] }),
);

export const FOLLOW_UP_STATUS_LABELS: Record<FollowUpStatus, string> = {
  pending: 'Pending',
  completed: 'Completed',
  cancelled: 'Cancelled',
};

export const RUN_STATUS_LABELS: Record<RunStatus, string> = {
  queued: 'Queued',
  running: 'Running',
  succeeded: 'Succeeded',
  failed: 'Failed',
  skipped: 'Skipped',
};

export const NOTIFICATION_STATUS_LABELS: Record<NotificationStatus, string> = {
  queued: 'Queued',
  sent: 'Sent',
  failed: 'Failed',
  suppressed: 'Suppressed',
  logged: 'Recorded only',
};

export const AI_KIND_LABELS: Record<AISuggestionKind, string> = {
  summary: 'Lead summary',
  insights: 'Lead insights',
  reply_draft: 'Reply draft',
  next_step: 'Next step',
  categorization: 'Categorisation (legacy)',
  priority: 'Priority (legacy)',
};

/** The four capabilities this build can generate; legacy kinds are read-only. */
export const AI_GENERATION_KINDS: readonly AIGenerationKind[] = [
  'summary',
  'insights',
  'reply_draft',
  'next_step',
];

export const AI_STATUS_LABELS: Record<AISuggestionStatus, string> = {
  ready: 'Ready for review',
  applied: 'Applied',
  dismissed: 'Dismissed',
  failed: 'Failed',
};

export const COURSE_SUGGESTIONS = [
  'JEE',
  'NEET',
  'IELTS',
  'Foundation',
  'CUET',
  'SAT',
  'General enquiry',
];

/** Variables the backend allow-lists in automation templates. */
export const TEMPLATE_VARIABLES = [
  'lead_name',
  'course_interest',
  'source',
  'lead_phone',
  'lead_email',
  'follow_up_due_at',
  'follow_up_notes',
  'status',
  'inactive_days',
];

export const DEMO_EMAIL = 'demo@leadflow.test';
export const DEMO_PASSWORD = 'leadflow1234';
