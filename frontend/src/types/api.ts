/**
 * Types mirrored from `docs/API_SPECIFICATION.md`.
 * Field names are snake_case on purpose: the mock adapter and the real HTTP
 * client return the same shapes, so pages are not rewritten in Phase 7.
 */

export type LeadStatus = 'new' | 'contacted' | 'qualified' | 'converted' | 'lost' | 'archived';
export type LeadPriority = 'low' | 'medium' | 'high' | 'urgent';
export type LeadSource =
  | 'website_form'
  | 'referral'
  | 'walk_in'
  | 'phone'
  | 'whatsapp'
  | 'social'
  | 'event'
  | 'other';
export type ContactMethod = 'email' | 'phone' | 'whatsapp' | 'sms';

export type Lead = {
  id: string;
  name: string;
  email: string | null;
  phone: string | null;
  course_interest: string | null;
  preferred_contact_method: ContactMethod | null;
  message: string | null;
  source: LeadSource;
  status: LeadStatus;
  priority: LeadPriority;
  owner_id: string | null;
  owner_name: string | null;
  enquiry_count: number;
  next_follow_up_at: string | null;
  last_contacted_at: string | null;
  last_activity_at: string;
  converted_at: string | null;
  created_at: string;
  updated_at: string;
};

export type LeadCounts = {
  notes: number;
  follow_ups_pending: number;
  follow_ups_completed: number;
  ai_suggestions: number;
};

export type LeadDetail = Lead & {
  counts: LeadCounts;
  recent_activity: Activity[];
};

export type Note = {
  id: string;
  lead_id: string;
  author_name: string;
  body: string;
  created_at: string;
  updated_at: string;
};

export type ActivityType =
  | 'lead_created'
  | 'lead_updated'
  | 'status_changed'
  | 'priority_changed'
  | 'owner_changed'
  | 'note_added'
  | 'note_updated'
  | 'note_deleted'
  | 'follow_up_scheduled'
  | 'follow_up_rescheduled'
  | 'follow_up_completed'
  | 'follow_up_cancelled'
  | 'automation_run'
  | 'notification_sent'
  | 'notification_failed'
  | 'ai_suggestion_generated'
  | 'ai_suggestion_applied'
  | 'lead_archived'
  | 'lead_restored'
  | 'duplicate_enquiry';

export type Activity = {
  id: string;
  lead_id: string;
  actor: {
    type: 'user' | 'system' | 'automation' | 'ai';
    user_id?: string | null;
    label: string;
  };
  type: ActivityType;
  summary: string;
  metadata: Record<string, unknown> | null;
  created_at: string;
};

export type FollowUpStatus = 'pending' | 'completed' | 'cancelled';

export type FollowUp = {
  id: string;
  lead_id: string;
  lead_name: string | null;
  assigned_to: string | null;
  assigned_to_name: string | null;
  notes: string | null;
  due_at: string;
  status: FollowUpStatus;
  is_overdue: boolean;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
};

export type FollowUpScope = 'today' | 'overdue' | 'upcoming' | 'completed' | 'all';

export type FollowUpCounts = {
  today: number;
  overdue: number;
  upcoming: number;
  completed: number;
};

export type FollowUpList = {
  items: FollowUp[];
  counts: FollowUpCounts;
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
};

export type AutomationTrigger =
  | 'lead_created'
  | 'lead_status_changed'
  | 'follow_up_due'
  | 'lead_inactive';

export type RunStatus = 'queued' | 'running' | 'succeeded' | 'failed' | 'skipped';

export type Automation = {
  id: string;
  key:
    | 'new_lead_acknowledgement'
    | 'owner_new_lead_alert'
    | 'follow_up_reminder'
    | 'inactive_lead_detection'
    | 'status_change_notification';
  name: string;
  description: string;
  trigger: AutomationTrigger;
  action_type: 'send_email' | 'create_follow_up';
  config: Record<string, unknown>;
  is_enabled: boolean;
  last_run: { status: RunStatus; at: string } | null;
  runs_last_24h: { succeeded: number; failed: number; skipped: number };
  updated_at: string;
};

export type AutomationRun = {
  id: string;
  automation_id: string;
  automation_name: string;
  lead_id: string | null;
  lead_name: string | null;
  trigger: AutomationTrigger;
  status: RunStatus;
  attempt_count: number;
  skip_reason: string | null;
  error_code: string | null;
  error_message: string | null;
  started_at: string;
  finished_at: string | null;
  created_at: string;
};

export type NotificationStatus = 'queued' | 'sent' | 'failed' | 'suppressed' | 'logged';

export type Notification = {
  id: string;
  lead_id: string | null;
  automation_run_id: string | null;
  channel: 'email';
  recipient: string;
  subject: string;
  status: NotificationStatus;
  provider: string | null;
  error_message: string | null;
  sent_at: string | null;
  created_at: string;
};

export type AISuggestionKind =
  | 'summary'
  | 'insights'
  | 'reply_draft'
  | 'next_step'
  // Legacy kinds remain readable/applicable but are not generated.
  | 'categorization'
  | 'priority';
export type AISuggestionStatus = 'ready' | 'applied' | 'dismissed' | 'failed';
export type AIGenerationKind = 'summary' | 'insights' | 'reply_draft' | 'next_step';
export type ReplyDraftTone = 'professional' | 'friendly' | 'concise';

export type AISuggestionContent = Record<string, unknown>;

export type AISuggestion = {
  id: string;
  lead_id: string;
  lead_name: string | null;
  kind: AISuggestionKind;
  status: AISuggestionStatus;
  provider: string | null;
  model: string | null;
  content: AISuggestionContent;
  latency_ms: number | null;
  cached: boolean;
  disclaimer: string;
  created_at: string;
};

export type AIStatus = {
  enabled: boolean;
  provider: string | null;
  model: string | null;
  reason: string;
  features: AISuggestionKind[];
};

export type Paginated<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
};

export type LeadListParams = {
  q?: string;
  status?: LeadStatus[];
  priority?: LeadPriority[];
  source?: LeadSource[];
  owner_id?: string;
  has_follow_up?: boolean;
  created_from?: string;
  created_to?: string;
  sort?: string;
  page?: number;
  page_size?: number;
};

export type LeadCreateInput = {
  name: string;
  email?: string | null;
  phone?: string | null;
  course_interest?: string | null;
  preferred_contact_method?: ContactMethod | null;
  message?: string | null;
  source?: LeadSource;
  priority?: LeadPriority;
  owner_id?: string | null;
};

export type LeadUpdateInput = Partial<
  Pick<
    Lead,
    | 'name'
    | 'email'
    | 'phone'
    | 'course_interest'
    | 'preferred_contact_method'
    | 'message'
    | 'status'
    | 'priority'
    | 'owner_id'
  >
>;

export type BulkAction = 'archive' | 'restore' | 'set_status' | 'set_priority' | 'assign';

export type BulkResult = {
  updated: number;
  skipped: Array<{ id: string; reason: string }>;
};

export type FollowUpListParams = {
  scope?: FollowUpScope;
  lead_id?: string;
  assigned_to?: string;
  page?: number;
  page_size?: number;
  sort?: string;
};

export type FollowUpCreateInput = {
  lead_id: string;
  due_at: string;
  notes?: string | null;
  assigned_to?: string | null;
};

export type FollowUpUpdateInput = {
  due_at?: string;
  notes?: string | null;
  assigned_to?: string | null;
};

export type DashboardSummary = {
  total_leads: number;
  new_leads: number;
  follow_ups_due: number;
  follow_ups_overdue: number;
  converted_leads: number;
  conversion_rate: number;
  period: { from: string; to: string; days: number; timezone: string };
};

export type TrendPoint = { date: string; created: number; converted: number };
export type SourcePoint = { source: LeadSource; count: number; percent: number };

export type AnalyticsOverview = {
  period: { from: string; to: string; timezone: string };
  total_leads: number;
  enquiries_in_period: number;
  converted_in_period: number;
  conversion_rate_all_time: number;
  cohort_conversion_rate: number;
  follow_up_completion_rate: number;
  avg_time_to_first_follow_up_hours: number | null;
};

export type TimeseriesPoint = { bucket_start: string; created: number; converted: number };

export type BreakdownItem = { key: string; label: string; count: number; percent: number };
export type BreakdownDimension = 'status' | 'source' | 'course';

export type FollowUpAnalytics = {
  completed: number;
  cancelled: number;
  overdue_open: number;
  pending_open: number;
  completion_rate: number;
  points: Array<{ bucket_start: string; completed: number; overdue: number }>;
};

export type User = {
  id: string;
  name: string;
  email: string;
  role: 'owner' | 'member';
  organization: Organization;
  last_login_at: string | null;
};

export type Organization = {
  id: string;
  name: string;
  display_name: string;
  slug: string;
  timezone: string;
  notify_email: string | null;
  public_form_key: string;
  is_demo: boolean;
};

export type AuthSession = {
  access_token: string;
  refresh_token: string;
  token_type: 'bearer';
  expires_in: number;
  user: User;
};

export type PublicFormInfo = {
  organization: { display_name: string };
  course_suggestions: string[];
  intro: string;
};

export type EnquiryInput = {
  name: string;
  email?: string | null;
  phone?: string | null;
  course_interest?: string | null;
  preferred_contact_method?: ContactMethod | null;
  message?: string | null;
  honeypot?: string;
};

export type EnquiryResult = {
  reference: string;
  received_at: string;
  duplicate: boolean;
};

export type MetaEnums = {
  lead_status: LeadStatus[];
  lead_priority: LeadPriority[];
  lead_source: LeadSource[];
  contact_method: ContactMethod[];
  course_suggestions: string[];
  follow_up_status: FollowUpStatus[];
};

export type Owner = {
  id: string;
  name: string;
  email: string;
  role: 'owner' | 'member';
};

export type DemoResetResult = {
  leads: number;
  follow_ups: number;
  activities: number;
  reset_at: string;
};
