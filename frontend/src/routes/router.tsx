import type { ComponentType } from 'react';
import { createBrowserRouter, Navigate, type RouteObject } from 'react-router-dom';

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

function page<M extends Record<string, unknown>>(load: () => Promise<M>, name: keyof M & string) {
  return async () => ({ Component: (await load())[name] as ComponentType });
}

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

export const routes: RouteObject[] = [
  {
    element: <AppLayout />,
    errorElement: <ErrorPage />,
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
                    lazy: page(() => import('./ProfileRoute'), 'ProfileRoute'),
                    handle: { title: 'Your profile' },
                  },
                  { path: '/documents', element: <Navigate to="/" replace /> },
                  { path: '/documents/:documentId', element: <Navigate to="/" replace /> },
                  { path: '/transactions', element: <Navigate to="/" replace /> },
                  { path: '/transactions/:importId', element: <Navigate to="/" replace /> },
                  { path: '/reconciliation', element: <Navigate to="/" replace /> },
                  { path: '/reconciliation/:runId', element: <Navigate to="/" replace /> },
                  { path: '/findings/:findingId', element: <Navigate to="/" replace /> },
                  { path: '/ask', element: <Navigate to="/" replace /> },
                  { path: '/calculate', element: <Navigate to="/" replace /> },
                  { path: '/calculations/:calculationId', element: <Navigate to="/" replace /> },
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
