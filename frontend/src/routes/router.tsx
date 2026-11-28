import type { ComponentType } from 'react';
import { createBrowserRouter, type RouteObject } from 'react-router-dom';

import { ForgotPasswordPage } from '../features/auth/pages/ForgotPasswordPage';
import { LoginPage } from '../features/auth/pages/LoginPage';
import { RegisterPage } from '../features/auth/pages/RegisterPage';
import { ResetPasswordPage } from '../features/auth/pages/ResetPasswordPage';
import { VerifyEmailPage } from '../features/auth/pages/VerifyEmailPage';
import { PageLoader } from '../shared/components/Loading';
import { AppLayout } from './AppLayout';
import { ErrorPage, NotFoundPage } from './ErrorPage';
import { PrivacyPage, TermsPage } from './LegalPage';
import { StatusPage } from './StatusPage';
import { HomeRoute } from './HomeRoute';
import { RequireAdmin } from './RequireAdmin';
import { RequireMember } from './RequireMember';
import { RequireSession } from './RequireSession';

/**
 * A page loaded only when first visited, so the landing and sign-in pages stay
 * small: everything behind sign-in is split into its own chunks.
 */
function page<M extends Record<string, unknown>>(load: () => Promise<M>, name: keyof M & string) {
  return async () => ({ Component: (await load())[name] as ComponentType });
}

/** One section of the admin dashboard, all loaded together on first visit. */
function section(
  name:
    | 'OverviewSection'
    | 'UsersSection'
    | 'EscalationsSection'
    | 'ActivitySection'
    | 'LawSection'
    | 'SpendSection'
    | 'AccountsInsight'
    | 'QuestionsInsight'
    | 'DocumentsInsight'
    | 'ReconciliationsInsight',
) {
  return page(() => import('../features/admin/pages/AdminSections'), name);
}

// Paths of the emailed links must match backend application/email_links.py.
export const routes: RouteObject[] = [
  {
    element: <AppLayout />,
    errorElement: <ErrorPage />,
    // While the first page's code loads, before anything else can show.
    hydrateFallbackElement: <PageLoader />,
    children: [
      { path: '/', element: <HomeRoute /> },
      { path: '/register', element: <RegisterPage />, handle: { title: 'Create your account' } },
      { path: '/login', element: <LoginPage />, handle: { title: 'Sign in' } },
      {
        path: '/verify-email',
        element: <VerifyEmailPage />,
        handle: { title: 'Confirm your email' },
      },
      {
        path: '/forgot-password',
        element: <ForgotPasswordPage />,
        handle: { title: 'Reset your password' },
      },
      {
        path: '/reset-password',
        element: <ResetPasswordPage />,
        handle: { title: 'Choose a new password' },
      },
      { path: '/status', element: <StatusPage />, handle: { title: 'System status' } },
      { path: '/privacy', element: <PrivacyPage />, handle: { title: 'Privacy policy' } },
      { path: '/terms', element: <TermsPage />, handle: { title: 'Terms of use' } },
      {
        element: <RequireSession />,
        children: [
          {
            // The admin dashboard has its own frame, apart from the chat.
            element: <RequireAdmin />,
            children: [
              {
                path: '/admin',
                lazy: page(() => import('./AdminLayout'), 'AdminLayout'),
                children: [
                  { index: true, lazy: section('OverviewSection'), handle: { title: 'Overview' } },
                  {
                    path: 'accounts',
                    lazy: section('AccountsInsight'),
                    handle: { title: 'Accounts', parent: '/admin' },
                  },
                  {
                    path: 'questions',
                    lazy: section('QuestionsInsight'),
                    handle: { title: 'Tax questions', parent: '/admin' },
                  },
                  {
                    path: 'documents',
                    lazy: section('DocumentsInsight'),
                    handle: { title: 'Documents', parent: '/admin' },
                  },
                  {
                    path: 'reconciliations',
                    lazy: section('ReconciliationsInsight'),
                    handle: { title: 'Reconciliations', parent: '/admin' },
                  },
                  { path: 'users', lazy: section('UsersSection'), handle: { title: 'Users' } },
                  {
                    path: 'escalations',
                    lazy: section('EscalationsSection'),
                    handle: { title: 'Escalations' },
                  },
                  {
                    path: 'activity',
                    lazy: section('ActivitySection'),
                    handle: { title: 'Activity log' },
                  },
                  { path: 'law', lazy: section('LawSection'), handle: { title: 'Law & rules' } },
                  {
                    path: 'spend',
                    lazy: section('SpendSection'),
                    handle: { title: 'Model spend' },
                  },
                ],
              },
            ],
          },
          {
            // Members only: an administrator is sent to the admin dashboard.
            element: <RequireMember />,
            children: [
              {
                lazy: page(() => import('./ChatShell'), 'ChatShell'),
                children: [
                  {
                    path: '/c/:conversationId',
                    lazy: page(() => import('./ChatRoute'), 'ChatRoute'),
                    handle: { title: 'Chat' },
                  },
                  {
                    path: '/profile',
                    lazy: page(
                      () => import('../features/profile/pages/ProfilePage'),
                      'ProfilePage',
                    ),
                    handle: { title: 'Your profile' },
                  },
                  {
                    path: '/documents',
                    lazy: page(
                      () => import('../features/documents/pages/DocumentsPage'),
                      'DocumentsPage',
                    ),
                    handle: { title: 'Documents' },
                  },
                  {
                    path: '/documents/:documentId',
                    lazy: page(
                      () => import('../features/documents/pages/DocumentReviewPage'),
                      'DocumentReviewPage',
                    ),
                    handle: { title: 'Document review' },
                  },
                  {
                    path: '/transactions',
                    lazy: page(
                      () => import('../features/reconciliation/pages/ImportsPage'),
                      'ImportsPage',
                    ),
                    handle: { title: 'Bank records' },
                  },
                  {
                    path: '/transactions/:importId',
                    lazy: page(
                      () => import('../features/reconciliation/pages/ImportPage'),
                      'ImportPage',
                    ),
                    handle: { title: 'Bank records import' },
                  },
                  {
                    path: '/reconciliation',
                    lazy: page(
                      () => import('../features/reconciliation/pages/ReconciliationPage'),
                      'ReconciliationPage',
                    ),
                    handle: { title: 'Reconciliation' },
                  },
                  {
                    path: '/reconciliation/:runId',
                    lazy: page(
                      () => import('../features/reconciliation/pages/RunReportPage'),
                      'RunReportPage',
                    ),
                    handle: { title: 'Reconciliation report' },
                  },
                  {
                    path: '/findings/:findingId',
                    lazy: page(
                      () => import('../features/reconciliation/pages/FindingPage'),
                      'FindingPage',
                    ),
                    handle: { title: 'Finding' },
                  },
                  {
                    path: '/ask',
                    lazy: page(() => import('../features/tax/pages/AskPage'), 'AskPage'),
                    handle: { title: 'Ask' },
                  },
                  {
                    path: '/calculate',
                    lazy: page(
                      () => import('../features/tax/pages/CalculatePage'),
                      'CalculatePage',
                    ),
                    handle: { title: 'Calculate tax' },
                  },
                  {
                    path: '/calculations/:calculationId',
                    lazy: page(
                      () => import('../features/tax/pages/CalculationPage'),
                      'CalculationPage',
                    ),
                    handle: { title: 'Tax calculation' },
                  },
                ],
              },
            ],
          },
        ],
      },
      { path: '*', element: <NotFoundPage />, handle: { title: 'Page not found' } },
    ],
  },
];

export const router = createBrowserRouter(routes);
