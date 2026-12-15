import type { Api, AuthInput, DateRange, RegisterInput } from './contracts';
import { ApiError } from './errors';
import type {
  Activity,
  AISuggestion,
  AIGenerationKind,
  AIStatus,
  AnalyticsOverview,
  AuthSession,
  Automation,
  AutomationRun,
  BreakdownDimension,
  BreakdownItem,
  BulkResult,
  DashboardSummary,
  DemoResetResult,
  EnquiryResult,
  FollowUp,
  FollowUpAnalytics,
  FollowUpList,
  FollowUpListParams,
  Lead,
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
} from '@/types/api';
import type { TokenPair } from './contracts';

/**
 * The backend origin, without a trailing slash. The version prefix is added
 * here so every page path stays readable and one environment change moves the
 * whole client.
 */
const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000').replace(
  /\/+$/,
  '',
);
const API_PREFIX = import.meta.env.VITE_API_PREFIX ?? '/api/v1';
/**
 * Free-tier hosts can take up to about a minute to wake from an idle spin-down.
 * The UI keeps its loading state and offers a retry on timeout; hosted builds
 * must configure VITE_API_BASE_URL (enforced in vite.config.ts).
 */
const REQUEST_TIMEOUT_MS = 75_000;
/** Auth endpoints that must never trigger a refresh retry. */
const NO_REFRESH_PATHS = [
  '/auth/login',
  '/auth/register',
  '/auth/refresh',
  '/auth/password/',
];

type AuthHandlers = {
  onTokensRefreshed?: (tokens: TokenPair) => void;
  onSessionExpired?: () => void;
};

let accessToken: string | null = null;
let refreshToken: string | null = null;
let handlers: AuthHandlers = {};
let refreshInFlight: Promise<boolean> | null = null;

/** Register the auth state bridge used by `AuthProvider`. */
export function configureAuthHandlers(next: AuthHandlers): () => void {
  handlers = next;
  return () => {
    if (handlers === next) handlers = {};
  };
}

/** Replace both tokens after login, registration or refresh rotation. */
export function setAuthTokens(tokens: TokenPair | null): void {
  accessToken = tokens?.access_token ?? null;
  refreshToken = tokens?.refresh_token ?? null;
}

type ErrorEnvelope = {
  error?: { code?: string; message?: string; details?: unknown; request_id?: string };
};

function networkError(): ApiError {
  return new ApiError(
    0,
    'network_error',
    'Could not reach the server. It may be starting up or your connection dropped. Try again.',
  );
}

async function fetchWithTimeout(
  path: string,
  init: RequestInit,
  token: string | null,
): Promise<Response> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  const headers = new Headers(init.headers);
  headers.set('Accept', 'application/json');
  if (init.body) headers.set('Content-Type', 'application/json');
  if (token) headers.set('Authorization', `Bearer ${token}`);
  try {
    return await fetch(`${BASE_URL}${API_PREFIX}${path}`, {
      ...init,
      headers,
      signal: controller.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError(
        0,
        'timeout',
        'The server is taking longer than expected to respond. It may be waking up; try again.',
      );
    }
    throw networkError();
  } finally {
    window.clearTimeout(timer);
  }
}

function parseJson<T>(body: string): (T & ErrorEnvelope) | null {
  if (!body) return null;
  try {
    return JSON.parse(body) as T & ErrorEnvelope;
  } catch {
    return null;
  }
}

function envelopeError(response: Response, body: (ErrorEnvelope & unknown) | null): ApiError {
  const envelope = (body as ErrorEnvelope | null)?.error;
  const requestId = envelope?.request_id ?? response.headers.get('x-request-id') ?? 'unknown';
  if (!envelope && [502, 503, 504].includes(response.status)) {
    return new ApiError(
      response.status,
      'service_unavailable',
      'The server is starting up or temporarily unavailable. Please try again in a moment.',
      null,
      requestId,
    );
  }
  return new ApiError(
    response.status,
    envelope?.code ?? 'request_failed',
    envelope?.message ?? 'The request could not be completed.',
    envelope?.details ?? null,
    requestId,
  );
}

async function rotateRefreshToken(): Promise<boolean> {
  if (!refreshToken) return false;
  if (refreshInFlight) return refreshInFlight;
  const current = refreshToken;
  refreshInFlight = (async () => {
    try {
      const response = await fetchWithTimeout(
        '/auth/refresh',
        { method: 'POST', body: JSON.stringify({ refresh_token: current }) },
        null,
      );
      if (!response.ok) return false;
      const pair = (await response.json()) as TokenPair;
      accessToken = pair.access_token;
      refreshToken = pair.refresh_token;
      handlers.onTokensRefreshed?.(pair);
      return true;
    } catch {
      return false;
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  retried = false,
): Promise<T> {
  const response = await fetchWithTimeout(path, init, accessToken);
  if (response.status === 204) return undefined as T;

  const text = await response.text();
  const body = parseJson<T>(text);

  if (response.ok) return body as T;

  const error = envelopeError(response, body);
  if (response.status === 401 && retried) {
    // The refresh succeeded but the retried request was still rejected: the
    // session was revoked. End it instead of refreshing again on every call.
    setAuthTokens(null);
    handlers.onSessionExpired?.();
    throw new ApiError(
      401,
      'session_expired',
      'Your session has expired. Sign in again.',
      null,
      error.requestId,
    );
  }
  const refreshable =
    response.status === 401 &&
    !retried &&
    !NO_REFRESH_PATHS.some((prefix) => path.startsWith(prefix)) &&
    refreshToken !== null;
  if (refreshable) {
    const rotated = await rotateRefreshToken();
    if (rotated) return request<T>(path, init, true);
    setAuthTokens(null);
    handlers.onSessionExpired?.();
    throw new ApiError(
      401,
      'session_expired',
      'Your session has expired. Sign in again.',
      null,
      error.requestId,
    );
  }
  throw error;
}

function query(params: Record<string, unknown>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === '') return;
    if (Array.isArray(value)) {
      if (value.length) search.set(key, value.join(','));
    } else {
      search.set(key, String(value));
    }
  });
  const text = search.toString();
  return text ? `?${text}` : '';
}

function rangeQuery(range: DateRange): Record<string, string> {
  return { from: range.from, to: range.to };
}

export const realApi: Api = {
  auth: {
    login: (input: AuthInput) =>
      request<AuthSession>('/auth/login', { method: 'POST', body: JSON.stringify(input) }),
    register: (input: RegisterInput) =>
      request<AuthSession>('/auth/register', { method: 'POST', body: JSON.stringify(input) }),
    forgotPassword: (email: string) =>
      request<{ message: string }>('/auth/password/forgot', {
        method: 'POST',
        body: JSON.stringify({ email }),
      }),
    resetPassword: (token: string, password: string) =>
      request<void>('/auth/password/reset', {
        method: 'POST',
        body: JSON.stringify({ token, password }),
      }),
    me: () => request<User>('/auth/me'),
    logout: () =>
      request<void>('/auth/logout', {
        method: 'POST',
        body: JSON.stringify({ refresh_token: refreshToken }),
      }),
  },

  organization: {
    get: () => request<Organization & { public_form_url: string }>('/organizations/me'),
    update: (input) =>
      request<Organization>('/organizations/me', {
        method: 'PATCH',
        body: JSON.stringify(input),
      }),
  },

  meta: {
    enums: () => request<MetaEnums>('/meta/enums'),
    owners: () => request<Owner[]>('/meta/owners'),
  },

  leads: {
    list: (params: LeadListParams = {}) =>
      request<Paginated<Lead>>(`/leads${query(params)}`),
    get: (id: string) => request<LeadDetail>(`/leads/${id}`),
    create: (input, options) =>
      request<Lead>(`/leads${query({ allow_duplicate: options?.allow_duplicate })}`, {
        method: 'POST',
        body: JSON.stringify(input),
      }),
    update: (id: string, input: LeadUpdateInput) =>
      request<Lead>(`/leads/${id}`, { method: 'PATCH', body: JSON.stringify(input) }),
    remove: (id: string) => request<void>(`/leads/${id}`, { method: 'DELETE' }),
    bulk: (ids: string[], action, value?: string | null) =>
      request<BulkResult>('/leads/bulk', {
        method: 'POST',
        body: JSON.stringify({ ids, action, value }),
      }),
  },

  notes: {
    list: async (leadId: string) => {
      const page = await request<Paginated<Note>>(
        `/leads/${leadId}/notes${query({ page_size: 100 })}`,
      );
      return page.items;
    },
    create: (leadId: string, body: string) =>
      request<Note>(`/leads/${leadId}/notes`, { method: 'POST', body: JSON.stringify({ body }) }),
    update: (noteId: string, body: string) =>
      request<Note>(`/notes/${noteId}`, { method: 'PATCH', body: JSON.stringify({ body }) }),
    remove: (noteId: string) => request<void>(`/notes/${noteId}`, { method: 'DELETE' }),
  },

  activity: {
    list: async (leadId: string) => {
      const page = await request<Paginated<Activity>>(
        `/leads/${leadId}/activity${query({ page_size: 100 })}`,
      );
      return page.items;
    },
  },

  followUps: {
    list: (params: FollowUpListParams = {}) =>
      request<FollowUpList>(`/follow-ups${query(params)}`),
    create: (input) =>
      request<FollowUp>('/follow-ups', { method: 'POST', body: JSON.stringify(input) }),
    update: (id, input) =>
      request<FollowUp>(`/follow-ups/${id}`, { method: 'PATCH', body: JSON.stringify(input) }),
    complete: (id) => request<void>(`/follow-ups/${id}/complete`, { method: 'POST' }),
    cancel: (id) => request<void>(`/follow-ups/${id}/cancel`, { method: 'POST' }),
    reopen: (id) => request<void>(`/follow-ups/${id}/reopen`, { method: 'POST' }),
  },

  automations: {
    list: () => request<Automation[]>('/automations'),
    emailStatus: () =>
      request<{ enabled: boolean; provider: string }>('/automations/email-status'),
    update: (id, input) =>
      request<Automation>(`/automations/${id}`, {
        method: 'PATCH',
        body: JSON.stringify(input),
      }),
    runs: (params = {}) =>
      request<Paginated<AutomationRun>>(
        `/automation-runs${query({
          automation_id: params.automation_id,
          status: params.status,
          page: params.page,
          page_size: params.page_size,
        })}`,
      ),
    notifications: (params = {}) =>
      request<Paginated<Notification>>(`/notifications${query(params)}`),
  },

  dashboard: {
    summary: (days: number) => request<DashboardSummary>(`/dashboard/summary${query({ days })}`),
    trends: (days: number) =>
      request<{ points: TrendPoint[] }>(`/dashboard/trends${query({ days })}`),
    sources: (days: number) =>
      request<{ items: SourcePoint[] }>(`/dashboard/sources${query({ days })}`),
    upcomingFollowUps: (limit = 5) =>
      request<FollowUp[]>(`/dashboard/upcoming-follow-ups${query({ limit })}`),
    recentActivity: (limit = 10) =>
      request<Activity[]>(`/dashboard/recent-activity${query({ limit })}`),
  },

  analytics: {
    overview: (range: DateRange) =>
      request<AnalyticsOverview>(`/analytics/overview${query(rangeQuery(range))}`),
    timeseries: (range: DateRange, interval: 'day' | 'week' | 'month') =>
      request<{ interval: string; points: TimeseriesPoint[] }>(
        `/analytics/timeseries${query({ ...rangeQuery(range), interval })}`,
      ),
    breakdown: (range: DateRange, dimension: BreakdownDimension) =>
      request<{ dimension: string; items: BreakdownItem[] }>(
        `/analytics/breakdown${query({ ...rangeQuery(range), dimension })}`,
      ),
    followUps: (range: DateRange) =>
      request<FollowUpAnalytics>(`/analytics/follow-ups${query(rangeQuery(range))}`),
  },

  ai: {
    status: () => request<AIStatus>('/ai/status'),
    suggestions: (leadId?: string) =>
      request<Paginated<AISuggestion>>(`/ai/suggestions${query({ lead_id: leadId })}`),
    generate: (
      leadId: string,
      kind: AIGenerationKind,
      options?: { tone?: ReplyDraftTone },
    ) => {
      const path = kind.replaceAll('_', '-');
      return request<AISuggestion>(`/ai/leads/${leadId}/${path}`, {
        method: 'POST',
        body: JSON.stringify(
          kind === 'reply_draft' ? { tone: options?.tone ?? 'professional' } : {},
        ),
      });
    },
    apply: (id: string) =>
      request<{ suggestion: AISuggestion; lead: Lead | null }>(
        `/ai/suggestions/${id}/apply`,
        { method: 'POST' },
      ),
    dismiss: (id: string) =>
      request<void>(`/ai/suggestions/${id}/dismiss`, { method: 'POST' }),
  },

  publicForm: {
    get: (formKey: string) => request<PublicFormInfo>(`/public/forms/${formKey}`),
    submit: (formKey: string, input) =>
      request<EnquiryResult>(`/public/forms/${formKey}/enquiries`, {
        method: 'POST',
        body: JSON.stringify(input),
      }),
  },

  demo: {
    reset: () => request<DemoResetResult>('/demo/reset', { method: 'POST' }),
  },
};
