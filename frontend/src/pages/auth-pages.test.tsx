import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterAll, beforeEach, describe, expect, it } from 'vitest';
import { AuthProvider } from '@/auth/AuthProvider';
import { LoginPage } from './auth/LoginPage';
import { RegisterPage } from './auth/RegisterPage';
import { ForgotPasswordPage } from './auth/ForgotPasswordPage';
import { ResetPasswordPage } from './auth/ResetPasswordPage';
import { DEMO_EMAIL, DEMO_PASSWORD } from '@/config/domain';
import { api } from '@/services';

function renderAuth(initial: string) {
  return render(
    <AuthProvider>
      <MemoryRouter initialEntries={[initial]}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/reset-password" element={<ResetPasswordPage />} />
          <Route path="/app" element={<p>Workspace home</p>} />
        </Routes>
      </MemoryRouter>
    </AuthProvider>,
  );
}

describe('auth pages', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterAll(async () => {
    // Leave the demo account on its documented password even if the reset test ran.
    await api.auth.forgotPassword(DEMO_EMAIL);
    await api.auth.resetPassword('demo-reset-token', DEMO_PASSWORD);
  });

  it('validates the sign-in form, rejects a wrong password and accepts the demo account', async () => {
    renderAuth('/login');

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByText('Enter your email address.')).toBeInTheDocument();
    expect(screen.getByText('Enter your password.')).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText('Email address'), DEMO_EMAIL);
    await userEvent.type(screen.getByLabelText('Password'), 'wrongpass1');
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByText('Email or password is incorrect.')).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Use demo credentials' }));
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByText('Workspace home')).toBeInTheDocument();
  });

  it('validates workspace registration fields', async () => {
    renderAuth('/register');

    expect(
      await screen.findByRole('heading', { name: 'Create your workspace' }),
    ).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Create workspace' }));

    expect(await screen.findByText('Enter your full name.')).toBeInTheDocument();
    expect(screen.getByText('Enter your institute or organisation name.')).toBeInTheDocument();
    expect(screen.getByText('Enter your email address.')).toBeInTheDocument();
    expect(screen.getByText('Enter your password.')).toBeInTheDocument();
    expect(screen.getByText('Repeat your password.')).toBeInTheDocument();
  });

  it('shows the mock reset link and completes a password reset', async () => {
    renderAuth('/forgot-password');

    expect(
      await screen.findByRole('heading', { name: 'Reset your password' }),
    ).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText('Email address'), DEMO_EMAIL);
    await userEvent.click(screen.getByRole('button', { name: 'Send reset link' }));

    expect(await screen.findByText('Check your email')).toBeInTheDocument();
    const continueLink = screen.getByRole('link', { name: /Continue to the reset screen/ });
    await userEvent.click(continueLink);

    expect(
      await screen.findByRole('heading', { name: 'Choose a new password' }),
    ).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText('New password'), 'leadflow5678');
    await userEvent.type(screen.getByLabelText('Confirm new password'), 'leadflow5678');
    await userEvent.click(screen.getByRole('button', { name: 'Update password' }));

    expect(await screen.findByText('Password updated')).toBeInTheDocument();

    const session = await api.auth.login({ email: DEMO_EMAIL, password: 'leadflow5678' });
    expect(session.user.email).toBe(DEMO_EMAIL);

    await waitFor(() => {
      expect(screen.getByRole('link', { name: 'Sign in' })).toBeInTheDocument();
    });
  });

  it('rejects an incomplete reset link', async () => {
    renderAuth('/reset-password');

    expect(
      await screen.findByRole('heading', { name: 'This link is incomplete' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Request a new link' })).toHaveAttribute(
      'href',
      '/forgot-password',
    );
  });
});
