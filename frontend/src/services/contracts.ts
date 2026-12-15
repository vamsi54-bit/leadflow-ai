import type {
  AIStatus,
  AISuggestion,
  AIGenerationKind,
  AnalyticsOverview,
  Automation,
  AutomationRun,
  BreakdownDimension,
  BreakdownItem,
  BulkAction,
  BulkResult,
  DashboardSummary,
  DemoResetResult,
  EnquiryInput,
  EnquiryResult,
  FollowUp,
  FollowUpAnalytics,
  FollowUpCreateInput,
  FollowUpList,
  FollowUpListParams,
  FollowUpUpdateInput,
  Lead,
  LeadCreateInput,
  LeadDetail,
  LeadListParams,
  LeadUpdateInput,
  MetaEnums,
  Note,
  Notification,
  Organization,
  Owner,
  Paginated,
  PublicFormInfo,
  ReplyDraftTone,
  SourcePoint,
  TimeseriesPoint,
  TrendPoint,
  User,
  AuthSession,
  Activity,
} from '@/types/api';

export type DateRange = { from: string; to: string };

export type AuthInput = { email: string; password: string };
export type RegisterInput = AuthInput & { name: string; organization_name: string };

/** Rotation pair returned by `/auth/refresh`; the user object stays cached. */
export type TokenPair = {
  access_token: string;
  refresh_token: string;
  token_type: 'bearer';
  expires_in: number;
};

/**
 * The price the pages pay for real data. Both the mock adapter and the HTTP
 * client implement this interface; Phase 7 only swaps the implementation.
 */
export type Api = {
  auth: {
    login(input: AuthInput): Promise<AuthSession>;
    register(input: RegisterInput): Promise<AuthSession>;
    forgotPassword(email: string): Promise<{ message: string }>;
    resetPassword(token: string, password: string): Promise<void>;
    me(): Promise<User>;
    logout(): Promise<void>;
  };
  organization: {
    get(): Promise<Organization & { public_form_url: string }>;
    update(input: Partial<Pick<Organization, 'name' | 'display_name' | 'timezone' | 'notify_email'>>): Promise<Organization>;
  };
  meta: {
    enums(): Promise<MetaEnums>;
    owners(): Promise<Owner[]>;
  };
  leads: {
    list(params?: LeadListParams): Promise<Paginated<Lead>>;
    get(id: string): Promise<LeadDetail>;
    create(input: LeadCreateInput, options?: { allow_duplicate?: boolean }): Promise<Lead>;
    update(id: string, input: LeadUpdateInput): Promise<Lead>;
    remove(id: string): Promise<void>;
    bulk(ids: string[], action: BulkAction, value?: string | null): Promise<BulkResult>;
  };
  notes: {
    list(leadId: string): Promise<Note[]>;
    create(leadId: string, body: string): Promise<Note>;
    update(noteId: string, body: string): Promise<Note>;
    remove(noteId: string): Promise<void>;
  };
  activity: {
    list(leadId: string): Promise<Activity[]>;
  };
  followUps: {
    list(params?: FollowUpListParams): Promise<FollowUpList>;
    create(input: FollowUpCreateInput): Promise<FollowUp>;
    update(id: string, input: FollowUpUpdateInput): Promise<FollowUp>;
    complete(id: string): Promise<void>;
    cancel(id: string): Promise<void>;
    reopen(id: string): Promise<void>;
  };
  automations: {
    list(): Promise<Automation[]>;
    emailStatus(): Promise<{
      enabled: boolean;
      provider: string;
    }>;
    update(id: string, input: { is_enabled?: boolean; config?: Record<string, unknown> }): Promise<Automation>;
    runs(params?: {
      automation_id?: string;
      status?: string[];
      page?: number;
      page_size?: number;
    }): Promise<Paginated<AutomationRun>>;
    notifications(params?: { page?: number; page_size?: number }): Promise<Paginated<Notification>>;
  };
  dashboard: {
    summary(days: number): Promise<DashboardSummary>;
    trends(days: number): Promise<{ points: TrendPoint[] }>;
    sources(days: number): Promise<{ items: SourcePoint[] }>;
    upcomingFollowUps(limit?: number): Promise<FollowUp[]>;
    recentActivity(limit?: number): Promise<Activity[]>;
  };
  analytics: {
    overview(range: DateRange): Promise<AnalyticsOverview>;
    timeseries(
      range: DateRange,
      interval: 'day' | 'week' | 'month',
    ): Promise<{ interval: string; points: TimeseriesPoint[] }>;
    breakdown(range: DateRange, dimension: BreakdownDimension): Promise<{ dimension: string; items: BreakdownItem[] }>;
    followUps(range: DateRange): Promise<FollowUpAnalytics>;
  };
  ai: {
    status(): Promise<AIStatus>;
    suggestions(leadId?: string): Promise<Paginated<AISuggestion>>;
    generate(
      leadId: string,
      kind: AIGenerationKind,
      options?: { tone?: ReplyDraftTone },
    ): Promise<AISuggestion>;
    apply(id: string): Promise<{ suggestion: AISuggestion; lead: Lead | null }>;
    dismiss(id: string): Promise<void>;
  };
  publicForm: {
    get(formKey: string): Promise<PublicFormInfo>;
    submit(formKey: string, input: EnquiryInput): Promise<EnquiryResult>;
  };
  demo: {
    reset(): Promise<DemoResetResult>;
  };
};
