import { createBrowserRouter, type RouteObject } from 'react-router-dom';

import { ForgotPasswordPage } from '../features/auth/pages/ForgotPasswordPage';
import { LoginPage } from '../features/auth/pages/LoginPage';
import { RegisterPage } from '../features/auth/pages/RegisterPage';
import { ResetPasswordPage } from '../features/auth/pages/ResetPasswordPage';
import { VerifyEmailPage } from '../features/auth/pages/VerifyEmailPage';
import { DocumentReviewPage } from '../features/documents/pages/DocumentReviewPage';
import { DocumentsPage } from '../features/documents/pages/DocumentsPage';
import { ProfilePage } from '../features/profile/pages/ProfilePage';
import { FindingPage } from '../features/reconciliation/pages/FindingPage';
import { ImportPage } from '../features/reconciliation/pages/ImportPage';
import { ImportsPage } from '../features/reconciliation/pages/ImportsPage';
import { ReconciliationPage } from '../features/reconciliation/pages/ReconciliationPage';
import { RunReportPage } from '../features/reconciliation/pages/RunReportPage';
import { AskPage } from '../features/tax/pages/AskPage';
import { CalculatePage } from '../features/tax/pages/CalculatePage';
import { CalculationPage } from '../features/tax/pages/CalculationPage';
import { AppLayout } from './AppLayout';
import { ChatRoute } from './ChatRoute';
import { ChatShell } from './ChatShell';
import { StatusPage } from './StatusPage';
import { HomeRoute } from './HomeRoute';
import { RequireSession } from './RequireSession';

// Paths of the emailed links must match backend application/email_links.py.
export const routes: RouteObject[] = [
  {
    element: <AppLayout />,
    children: [
      { path: '/', element: <HomeRoute /> },
      { path: '/register', element: <RegisterPage /> },
      { path: '/login', element: <LoginPage /> },
      { path: '/verify-email', element: <VerifyEmailPage /> },
      { path: '/forgot-password', element: <ForgotPasswordPage /> },
      { path: '/reset-password', element: <ResetPasswordPage /> },
      { path: '/status', element: <StatusPage /> },
      {
        element: <RequireSession />,
        children: [
          {
            element: <ChatShell />,
            children: [
              { path: '/c/:conversationId', element: <ChatRoute /> },
              { path: '/profile', element: <ProfilePage /> },
              { path: '/documents', element: <DocumentsPage /> },
              { path: '/documents/:documentId', element: <DocumentReviewPage /> },
              { path: '/transactions', element: <ImportsPage /> },
              { path: '/transactions/:importId', element: <ImportPage /> },
              { path: '/reconciliation', element: <ReconciliationPage /> },
              { path: '/reconciliation/:runId', element: <RunReportPage /> },
              { path: '/findings/:findingId', element: <FindingPage /> },
              { path: '/ask', element: <AskPage /> },
              { path: '/calculate', element: <CalculatePage /> },
              { path: '/calculations/:calculationId', element: <CalculationPage /> },
            ],
          },
        ],
      },
    ],
  },
];

export const router = createBrowserRouter(routes);
