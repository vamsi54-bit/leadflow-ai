import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from './errors';
import {
  configureAuthHandlers,
  realApi,
  setAuthTokens,
} from './real';

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

const ME = {
  id: '11111111-1111-4111-8111-111111111111',
  name: 'Asha Verma',
  email: 'asha@example.com',
  role: 'owner',
  organization: {
    id: '22222222-2222-4222-8222-222222222222',
    name: 'Verma Academy',
    display_name: 'Verma Academy',
    slug: 'verma-academy',
    timezone: 'Asia/Kolkata',
    notify_email: null,
    public_form_key: 'abc',
    is_demo: false,
  },
  last_login_at: null,
};

function tokens(access = 'access-1', refresh = 'refresh-1') {
  return {
    access_token: access,
    refresh_token: refresh,
    token_type: 'bearer' as const,
    expires_in: 3600,
  };
}

describe('real HTTP adapter', () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
    setAuthTokens(null);
    configureAuthHandlers({});
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('prefixes the API version and sends the bearer token', async () => {
    setAuthTokens(tokens());
    fetchMock.mockResolvedValueOnce(json(200, ME));

    await realApi.auth.me();

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe('http://localhost:8000/api/v1/auth/me');
    const headers = new Headers(init?.headers);
    expect(headers.get('Authorization')).toBe('Bearer access-1');
    expect(headers.get('Accept')).toBe('application/json');
  });

  it('rotates a refresh token once when parallel requests receive 401', async () => {
    setAuthTokens(tokens('expired-access', 'refresh-old'));
    const wire = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith('/auth/refresh')) {
        return json(200, tokens('access-new', 'refresh-new'));
      }
      return json(200, ME);
    });
    const rotated = vi.fn();
    configureAuthHandlers({ onTokensRefreshed: rotated });

    let attempts = 0;
    fetchMock.mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/auth/refresh')) return wire(input);
      attempts += 1;
      return attempts <= 2 ? json(401, { error: { code: 'unauthorized' } }) : wire(input);
    });

    const [first, second] = await Promise.all([realApi.auth.me(), realApi.auth.me()]);

    expect(first.email).toBe('asha@example.com');
    expect(second.email).toBe('asha@example.com');
    const refreshCalls = fetchMock.mock.calls.filter(([url]) =>
      String(url).endsWith('/auth/refresh'),
    );
    expect(refreshCalls).toHaveLength(1);
    expect(rotated).toHaveBeenCalledTimes(1);
    expect(rotated).toHaveBeenCalledWith(tokens('access-new', 'refresh-new'));

    const retried = fetchMock.mock.calls.at(-1);
    expect(new Headers(retried?.[1]?.headers).get('Authorization')).toBe('Bearer access-new');
  });

  it('does not retry a rejected login and preserves the server message', async () => {
    fetchMock.mockResolvedValueOnce(
      json(401, {
        error: {
          code: 'invalid_credentials',
          message: 'Email or password is incorrect.',
          details: null,
          request_id: 'req-1',
        },
      }),
    );

    const failure = realApi.auth.login({ email: 'asha@example.com', password: 'wrong' });

    await expect(failure).rejects.toBeInstanceOf(ApiError);
    await expect(failure).rejects.toMatchObject({
      status: 401,
      code: 'invalid_credentials',
      requestId: 'req-1',
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('ends the session when refresh is rejected', async () => {
    setAuthTokens(tokens('expired-access', 'refresh-old'));
    const expired = vi.fn();
    configureAuthHandlers({ onSessionExpired: expired });
    fetchMock.mockImplementation(async () =>
      json(401, { error: { code: 'unauthorized', message: 'Session revoked.' } }),
    );

    await expect(realApi.leads.list()).rejects.toMatchObject({
      code: 'session_expired',
      status: 401,
    });
    expect(expired).toHaveBeenCalledTimes(1);
  });

  it('maps a network failure to a readable error', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'));

    await expect(realApi.dashboard.summary(7)).rejects.toMatchObject({
      status: 0,
      code: 'network_error',
    });
  });

  it('maps a gateway HTML page during cold start to a readable error', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response('<html><body>Application is starting</body></html>', {
        status: 503,
        headers: { 'Content-Type': 'text/html', 'x-request-id': 'edge-1' },
      }),
    );

    await expect(realApi.auth.login({ email: 'asha@example.com', password: 'secret123' }))
      .rejects.toMatchObject({
        status: 503,
        code: 'service_unavailable',
        message:
          'The server is starting up or temporarily unavailable. Please try again in a moment.',
        requestId: 'edge-1',
      });
  });

  it('unwraps paged notes and activity responses', async () => {
    setAuthTokens(tokens());
    fetchMock.mockResolvedValueOnce(
      json(200, {
        items: [{ id: 'note-1', lead_id: 'lead-1', author_name: 'Asha', body: 'Call back' }],
        total: 1,
        page: 1,
        page_size: 100,
        total_pages: 1,
      }),
    );

    const notes = await realApi.notes.list('lead-1');

    expect(notes).toHaveLength(1);
    expect(notes[0].body).toBe('Call back');
    expect(String(fetchMock.mock.calls[0][0])).toContain(
      '/api/v1/leads/lead-1/notes?page_size=100',
    );
  });

  it('maps AI capability kinds to their documented paths', async () => {
    setAuthTokens(tokens());
    fetchMock.mockImplementation(async () => json(200, { id: 's-1', kind: 'next_step' }));

    await realApi.ai.generate('lead-1', 'next_step');
    await realApi.ai.generate('lead-1', 'reply_draft', { tone: 'friendly' });

    const [nextUrl, nextInit] = fetchMock.mock.calls[0];
    const [replyUrl, replyInit] = fetchMock.mock.calls[1];
    expect(nextUrl).toBe('http://localhost:8000/api/v1/ai/leads/lead-1/next-step');
    expect(JSON.parse(String(nextInit?.body))).toEqual({});
    expect(replyUrl).toBe('http://localhost:8000/api/v1/ai/leads/lead-1/reply-draft');
    expect(JSON.parse(String(replyInit?.body))).toEqual({ tone: 'friendly' });
  });
});
