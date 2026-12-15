import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppShell } from './AppShell';
import { AuthContext, type AuthContextValue } from '@/auth/auth-context';
import type { User } from '@/types/api';

const STORAGE_KEY = 'leadflow.sidebar.collapsed';

const user: User = {
  id: 'usr_demo',
  name: 'Demo Owner',
  email: 'demo@leadflow.test',
  role: 'owner',
  organization: {
    id: 'org_demo',
    name: 'Verma Academy',
    display_name: 'Verma Academy',
    slug: 'verma-academy',
    timezone: 'Asia/Kolkata',
    notify_email: 'frontdesk@verma.example',
    public_form_key: 'verma-academy',
    is_demo: true,
  },
  last_login_at: null,
};

const auth: AuthContextValue = {
  user,
  status: 'authenticated',
  login: async () => user,
  register: async () => user,
  logout: async () => undefined,
  refresh: async () => undefined,
  setUser: () => undefined,
};

function renderShell() {
  return render(
    <AuthContext.Provider value={auth}>
      <MemoryRouter initialEntries={['/app']}>
        <Routes>
          <Route path="/app" element={<AppShell />}>
            <Route index element={<p>Page content</p>} />
          </Route>
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

describe('AppShell', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it('renders a skip link, navigation and the routed content', () => {
    renderShell();
    expect(screen.getByRole('link', { name: 'Skip to content' })).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Primary' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Leads' })).toHaveAttribute('href', '/app/leads');
    expect(screen.getByText('Page content')).toBeInTheDocument();
  });

  it('persists the collapsed sidebar preference', async () => {
    renderShell();
    const collapse = screen.getByRole('button', { name: 'Collapse sidebar' });

    await userEvent.click(collapse);

    expect(window.localStorage.getItem(STORAGE_KEY)).toBe('1');
    expect(screen.getByRole('button', { name: 'Expand sidebar' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
  });

  it('removes the closed mobile drawer from the tab order and focuses it when opened', async () => {
    vi.spyOn(window, 'matchMedia').mockImplementation(
      (query) =>
        ({
          matches: false,
          media: query,
          onchange: null,
          addListener: () => undefined,
          removeListener: () => undefined,
          addEventListener: () => undefined,
          removeEventListener: () => undefined,
          dispatchEvent: () => false,
        }) as unknown as MediaQueryList,
    );

    renderShell();

    const sidebar = document.querySelector('aside');
    expect(sidebar).toHaveAttribute('inert');
    expect(sidebar).toHaveAttribute('aria-hidden', 'true');

    const menuButton = screen.getByRole('button', { name: 'Open navigation' });
    expect(menuButton).toHaveAttribute('aria-expanded', 'false');
    await userEvent.click(menuButton);

    expect(menuButton).toHaveAttribute('aria-expanded', 'true');
    expect(sidebar).not.toHaveAttribute('inert');
    expect(sidebar).not.toHaveAttribute('aria-hidden');
    expect(screen.getByRole('button', { name: 'Close navigation' })).toHaveFocus();
  });
});
