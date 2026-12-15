import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { api, isApiError, usingMocks } from '@/services';
import { configureAuthHandlers, setAuthTokens } from '@/services/real';
import type { AuthSession, User } from '@/types/api';
import type { AuthInput, RegisterInput } from '@/services/contracts';
import { AuthContext, type AuthStatus } from './auth-context';

const SESSION_KEY = 'leadflow.session';

function readSession(): AuthSession | null {
  try {
    const raw = window.localStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as AuthSession;
    if (!parsed?.user || !parsed.access_token || !parsed.refresh_token) return null;
    return parsed;
  } catch {
    return null;
  }
}

function writeSession(session: AuthSession | null): void {
  try {
    if (session) window.localStorage.setItem(SESSION_KEY, JSON.stringify(session));
    else window.localStorage.removeItem(SESSION_KEY);
  } catch {
    // Private browsing can block storage; the session still lives in memory.
  }
}

function rememberSession(session: AuthSession): void {
  setAuthTokens({
    access_token: session.access_token,
    refresh_token: session.refresh_token,
    token_type: session.token_type,
    expires_in: session.expires_in,
  });
  writeSession(session);
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUserState] = useState<User | null>(null);
  const [status, setStatus] = useState<AuthStatus>('loading');

  // Keep the HTTP client's tokens in sync with rotated pairs, and collapse to
  // the anonymous state when the backend rejects the refresh token.
  useEffect(() => {
    if (usingMocks) return undefined;
    return configureAuthHandlers({
      onTokensRefreshed: (tokens) => {
        const current = readSession();
        if (!current) return;
        writeSession({
          ...current,
          access_token: tokens.access_token,
          refresh_token: tokens.refresh_token,
          expires_in: tokens.expires_in,
          token_type: tokens.token_type,
        });
      },
      onSessionExpired: () => {
        setAuthTokens(null);
        writeSession(null);
        setUserState(null);
        setStatus('anonymous');
      },
    });
  }, []);

  useEffect(() => {
    const session = readSession();
    if (!session) {
      setStatus('anonymous');
      return;
    }
    rememberSession(session);
    let active = true;
    api.auth
      .me()
      .then((me) => {
        if (!active) return;
        const current = readSession() ?? session;
        writeSession({ ...current, user: me });
        setUserState(me);
        setStatus('authenticated');
      })
      .catch((error: unknown) => {
        if (!active) return;
        // Only a rejected token means the session is gone. A network outage or
        // a 5xx must not sign the user out: keep the persisted session so the
        // next reload can revalidate, and let pages show their retry states.
        if (isApiError(error) && error.status === 401) {
          setAuthTokens(null);
          writeSession(null);
          setUserState(null);
          setStatus('anonymous');
          return;
        }
        setUserState(session.user);
        setStatus('authenticated');
      });
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (input: AuthInput) => {
    const session = await api.auth.login(input);
    rememberSession(session);
    setUserState(session.user);
    setStatus('authenticated');
    return session.user;
  }, []);

  const register = useCallback(async (input: RegisterInput) => {
    const session = await api.auth.register(input);
    rememberSession(session);
    setUserState(session.user);
    setStatus('authenticated');
    return session.user;
  }, []);

  const logout = useCallback(async () => {
    // Start revocation, then clear the local session immediately: a slow or
    // unreachable server must not leave the user visually signed in.
    const pending = api.auth.logout().catch(() => undefined);
    setAuthTokens(null);
    writeSession(null);
    setUserState(null);
    setStatus('anonymous');
    await pending;
  }, []);

  const refresh = useCallback(async () => {
    const me = await api.auth.me();
    const current = readSession();
    if (current) writeSession({ ...current, user: me });
    setUserState(me);
  }, []);

  const setUser = useCallback((next: User) => {
    const current = readSession();
    if (current) writeSession({ ...current, user: next });
    setUserState(next);
  }, []);

  const value = useMemo(
    () => ({ user, status, login, register, logout, refresh, setUser }),
    [user, status, login, register, logout, refresh, setUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
