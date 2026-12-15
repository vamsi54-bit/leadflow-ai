import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { ReactElement } from 'react';
import { AuthContext, type AuthContextValue } from '@/auth/auth-context';
import { ToastProvider } from '@/components/ui/Toast';
import { fromDaysAgo, formatDate } from '@/utils/format';
import { api } from '@/services';
import type { User } from '@/types/api';
import { DashboardPage } from './app/DashboardPage';
import { LeadsPage } from './app/LeadsPage';
import { LeadDetailPage } from './app/LeadDetailPage';
import { FollowUpsPage } from './app/FollowUpsPage';
import { AutomationPage } from './app/AutomationPage';
import { AnalyticsPage } from './app/AnalyticsPage';
import { AIPage } from './app/AIPage';
import { SettingsPage } from './app/SettingsPage';
import { PublicEnquiryPage } from './public/PublicEnquiryPage';

async function authValue(): Promise<AuthContextValue> {
  const user = await api.auth.me();
  return {
    user,
    status: 'authenticated',
    login: async () => user,
    register: async () => user,
    logout: async () => undefined,
    refresh: async () => undefined,
    setUser: (next: User) => void next,
  };
}

async function renderPage(
  element: ReactElement,
  { path = '/app', initial = '/app' }: { path?: string; initial?: string } = {},
) {
  const auth = await authValue();
  return render(
    <ToastProvider>
      <AuthContext.Provider value={auth}>
        <MemoryRouter initialEntries={[initial]}>
          <Routes>
            <Route path={path} element={element} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    </ToastProvider>,
  );
}

describe('product pages', () => {
  beforeEach(async () => {
    window.localStorage.clear();
    await api.demo.reset();
  });

  it('shows dashboard metrics from the seed data and changes period', async () => {
    await renderPage(<DashboardPage />);

    expect(await screen.findByText('Active leads')).toBeInTheDocument();
    expect(await screen.findByText('248')).toBeInTheDocument();
    expect(screen.getByText('27.0% of active leads')).toBeInTheDocument();
    expect(screen.getByText(/for the last 7 days/)).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: '30 days' }));

    await waitFor(() => {
      expect(screen.getByText(/for the last 30 days/)).toBeInTheDocument();
    });
  });

  it('filters the lead list from the URL', async () => {
    await renderPage(<LeadsPage />, {
      path: '/app/leads',
      initial: '/app/leads?q=Aarohi',
    });

    expect(await screen.findAllByText('Aarohi Joseph')).not.toHaveLength(0);
    expect(screen.getByText(/of \d+ leads/)).toBeInTheDocument();
  });

  it('creates a lead from the dialog and shows it in the list', async () => {
    await renderPage(<LeadsPage />, { path: '/app/leads', initial: '/app/leads' });
    expect(await screen.findByText(/of 248 leads/)).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Add lead' }));
    const dialog = await screen.findByRole('dialog', { name: 'Add a lead' });

    await userEvent.click(within(dialog).getByRole('button', { name: 'Add lead' }));
    expect(await within(dialog).findByText(/Enter the lead/)).toBeInTheDocument();

    await userEvent.type(within(dialog).getByLabelText(/^Name/), 'Test Applicant');
    await userEvent.type(within(dialog).getByLabelText('Email'), 'test.applicant@example.com');
    await userEvent.click(within(dialog).getByRole('button', { name: 'Add lead' }));

    expect(await screen.findByText('Lead added')).toBeInTheDocument();
    // The list renders a desktop table and a mobile card list; both contain the
    // new lead once the refetch lands, so count matches instead of assuming one.
    expect(await screen.findAllByText('Test Applicant')).not.toHaveLength(0);
  });

  it('shows a lead detail and records a note', async () => {
    const { items } = await api.leads.list({ page_size: 1 });
    const lead = items[0];

    await renderPage(<LeadDetailPage />, {
      path: '/app/leads/:leadId',
      initial: `/app/leads/${lead.id}`,
    });

    expect(await screen.findByRole('heading', { name: lead.name })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Pipeline' })).toBeInTheDocument();

    const note = 'Integration note from the product test.';
    await userEvent.type(screen.getByLabelText('Add a note'), note);
    await userEvent.click(screen.getByRole('button', { name: 'Add note' }));

    expect(await screen.findByText(note)).toBeInTheDocument();
    expect(await screen.findAllByText('Note added')).not.toHaveLength(0);
  });

  it('switches follow-up buckets in the follow-up centre', async () => {
    await renderPage(<FollowUpsPage />, {
      path: '/app/follow-ups',
      initial: '/app/follow-ups?scope=overdue',
    });

    expect(await screen.findByText('4 follow-ups in this view')).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: /Today/ }));

    expect(await screen.findByText('14 follow-ups in this view')).toBeInTheDocument();
  });

  it('toggles an automation and saves its configuration', async () => {
    await renderPage(<AutomationPage />);

    expect(
      await screen.findByRole('heading', { name: 'Acknowledge new enquiries' }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: 'Revive inactive leads' }),
    ).toBeInTheDocument();

    const toggle = screen.getByRole('switch', { name: 'Enable Revive inactive leads' });
    await userEvent.click(toggle);
    expect(await screen.findByText('Workflow enabled')).toBeInTheDocument();

    const configureButtons = screen.getAllByRole('button', { name: 'Configure' });
    await userEvent.click(configureButtons[3]);

    const dialog = await screen.findByRole('dialog', {
      name: 'Configure: Revive inactive leads',
    });
    const days = within(dialog).getByLabelText('Inactive after (days)');
    await userEvent.clear(days);
    await userEvent.type(days, '10');
    await userEvent.click(within(dialog).getByRole('button', { name: 'Save workflow' }));

    expect(await screen.findByText('Workflow updated')).toBeInTheDocument();
  });

  it('renders analytics charts with a readable summary and a new range', async () => {
    await renderPage(<AnalyticsPage />);

    expect(await screen.findByText('Cohort conversion')).toBeInTheDocument();
    expect(
      await screen.findByText(/enquiries created, .* of them now converted/),
    ).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: '7 days' }));

    await waitFor(() => {
      expect(
        screen.getAllByText(new RegExp(formatDate(fromDaysAgo(7)))).length,
      ).toBeGreaterThan(0);
    });
  });

  it('applies a stored demo AI suggestion', async () => {
    await renderPage(<AIPage />);

    expect(await screen.findByText(/3 ready for review/)).toBeInTheDocument();
    expect(screen.getAllByText(/Stored sample/).length).toBeGreaterThan(0);

    const apply = (await screen.findAllByRole('button', { name: 'Apply' })).find(
      (button) => !(button as HTMLButtonElement).disabled,
    );
    expect(apply).toBeDefined();
    await userEvent.click(apply!);

    expect(await screen.findByText('Suggestion applied')).toBeInTheDocument();
    expect(await screen.findByText(/2 ready for review/)).toBeInTheDocument();
  });

  it('copies the public enquiry link and saves the workspace form', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText },
    });

    await renderPage(<SettingsPage />);

    expect(await screen.findByText('Verma Academy')).toBeInTheDocument();
    expect(await screen.findByText('Public enquiry form')).toBeInTheDocument();

    await userEvent.click(await screen.findByRole('button', { name: 'Copy' }));

    expect(writeText).toHaveBeenCalledWith(
      expect.stringContaining('/enquiry/verma-academy-demo'),
    );
    expect(await screen.findByText('Public form link copied')).toBeInTheDocument();

    const displayName = screen.getByLabelText(/Display name/);
    await userEvent.clear(displayName);
    await userEvent.type(displayName, 'Verma Academy QA');
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    expect(await screen.findByText('Workspace updated')).toBeInTheDocument();
  });
});

describe('public enquiry form', () => {
  beforeEach(async () => {
    window.localStorage.clear();
    await api.demo.reset();
  });

  it('validates, accepts an enquiry and recognises a repeat contact', async () => {
    await renderPage(<PublicEnquiryPage />, {
      path: '/enquiry/:formKey',
      initial: '/enquiry/verma-academy-demo',
    });

    expect(
      await screen.findByRole('heading', { name: 'Tell us what you are preparing for' }),
    ).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Send enquiry' }));

    expect(await screen.findByText('Enter your name.')).toBeInTheDocument();
    expect(
      screen.getAllByText('Add an email address or a phone number so we can reply.').length,
    ).toBeGreaterThan(0);

    await userEvent.type(screen.getByLabelText(/Student or parent name/), 'Public Test');
    await userEvent.type(screen.getByLabelText('Email address'), 'public.test@example.com');
    await userEvent.type(screen.getByLabelText('Anything else?'), 'Please share the fee structure.');
    await userEvent.click(screen.getByRole('button', { name: 'Send enquiry' }));

    expect(await screen.findByRole('heading', { name: 'Enquiry received' })).toBeInTheDocument();
    expect(screen.getByText(/LF-/)).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Send another enquiry' }));
    await userEvent.type(screen.getByLabelText(/Student or parent name/), 'Public Test');
    await userEvent.type(screen.getByLabelText('Email address'), 'public.test@example.com');
    await userEvent.type(screen.getByLabelText('Anything else?'), 'One more question about timings.');
    await userEvent.click(screen.getByRole('button', { name: 'Send enquiry' }));

    expect(await screen.findByRole('heading', { name: 'Your message was added' })).toBeInTheDocument();
  });

  it('shows the not-found state for an unknown form key', async () => {
    // Suppress the expected 404 rejection from the mock adapter in this test.
    const spy = vi.spyOn(console, 'error').mockImplementation(() => undefined);

    await renderPage(<PublicEnquiryPage />, {
      path: '/enquiry/:formKey',
      initial: '/enquiry/does-not-exist',
    });

    expect(await screen.findByText('This enquiry form is not available')).toBeInTheDocument();
    spy.mockRestore();
  });
});
