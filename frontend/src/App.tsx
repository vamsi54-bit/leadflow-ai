import { createBrowserRouter } from 'react-router-dom';
import { Spinner } from '@/components/ui/Spinner';
import { AppShell } from '@/layouts/AppShell';
import { RequireAuth, PublicOnly } from '@/auth/guards';
import { LandingPage } from '@/pages/LandingPage';
import { NotFoundPage } from '@/pages/NotFoundPage';
import { PublicNotFoundPage } from '@/pages/PublicNotFoundPage';
import { RouteErrorPage } from '@/pages/RouteErrorPage';
import { LoginPage } from '@/pages/auth/LoginPage';
import { RegisterPage } from '@/pages/auth/RegisterPage';
import { ForgotPasswordPage } from '@/pages/auth/ForgotPasswordPage';
import { ResetPasswordPage } from '@/pages/auth/ResetPasswordPage';
import { PublicEnquiryPage } from '@/pages/public/PublicEnquiryPage';
import { DashboardPage } from '@/pages/app/DashboardPage';
import { LeadsPage } from '@/pages/app/LeadsPage';
import { LeadDetailPage } from '@/pages/app/LeadDetailPage';
import { FollowUpsPage } from '@/pages/app/FollowUpsPage';
import { AutomationPage } from '@/pages/app/AutomationPage';
import { AnalyticsPage } from '@/pages/app/AnalyticsPage';
import { AIPage } from '@/pages/app/AIPage';
import { SettingsPage } from '@/pages/app/SettingsPage';

function WorkspaceLoading() {
  return (
    <div className="flex min-h-full items-center justify-center p-8">
      <Spinner label="Loading workspace" />
    </div>
  );
}

/**
 * Public marketing and enquiry routes sit outside the authenticated shell.
 * Every product screen hangs off `/app` behind `RequireAuth`, and the auth
 * screens are wrapped in `PublicOnly` so a signed-in person is sent back to the
 * workspace instead of seeing a second login form.
 */
export const router = createBrowserRouter([
  {
    path: '/',
    element: <LandingPage />,
    errorElement: <RouteErrorPage />,
  },
  {
    path: '/login',
    element: (
      <PublicOnly>
        <LoginPage />
      </PublicOnly>
    ),
    errorElement: <RouteErrorPage />,
  },
  {
    path: '/register',
    element: (
      <PublicOnly>
        <RegisterPage />
      </PublicOnly>
    ),
    errorElement: <RouteErrorPage />,
  },
  {
    path: '/forgot-password',
    element: (
      <PublicOnly>
        <ForgotPasswordPage />
      </PublicOnly>
    ),
    errorElement: <RouteErrorPage />,
  },
  {
    path: '/reset-password',
    element: (
      <PublicOnly>
        <ResetPasswordPage />
      </PublicOnly>
    ),
    errorElement: <RouteErrorPage />,
  },
  {
    path: '/enquiry/:formKey',
    element: <PublicEnquiryPage />,
    errorElement: <RouteErrorPage />,
  },
  {
    path: '/app',
    element: (
      <RequireAuth>
        <AppShell />
      </RequireAuth>
    ),
    hydrateFallbackElement: <WorkspaceLoading />,
    errorElement: <RouteErrorPage />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'leads', element: <LeadsPage /> },
      { path: 'leads/:leadId', element: <LeadDetailPage /> },
      { path: 'follow-ups', element: <FollowUpsPage /> },
      { path: 'automation', element: <AutomationPage /> },
      { path: 'analytics', element: <AnalyticsPage /> },
      { path: 'ai', element: <AIPage /> },
      { path: 'settings', element: <SettingsPage /> },
      ...(import.meta.env.DEV
        ? [
            {
              path: 'dev/components',
              lazy: async () => {
                const module = await import('@/pages/dev/Components');
                return { Component: module.ComponentGallery };
              },
            },
          ]
        : []),
      { path: '*', element: <NotFoundPage /> },
    ],
  },
  {
    path: '*',
    element: <PublicNotFoundPage />,
    errorElement: <RouteErrorPage />,
  },
]);
