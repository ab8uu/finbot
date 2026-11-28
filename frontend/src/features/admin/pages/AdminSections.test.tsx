import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { OverviewSection, UsersSection } from './AdminSections';

const overview = {
  counts: {
    users_by_role: { CITIZEN: 3, PLATFORM_ADMIN: 1 },
    users_verified: 4,
    users_consented: 2,
    users_locked: 0,
    users_suspended: 1,
    documents_by_status: { EXTRACTED: 2 },
    imports_by_status: {},
    runs_by_status: { COMPLETED: 1 },
    findings_by_status: { OPEN: 3 },
    questions_by_outcome: { ANSWERED: 5, OUT_OF_SCOPE: 1 },
    calculations_by_outcome: {},
    conversations: 6,
    jobs_by_status: {},
  },
  activity: [{ day: '2026-11-16', registrations: 1, documents: 0, questions: 2, calculations: 0 }],
  knowledge_base: null,
  rules: [
    {
      rule_id: 'salary_tax',
      version: 'ty2026_v1',
      tax_year: 2026,
      active: true,
      failing_case: null,
    },
  ],
  spend: { spent_usd: 2.5, budget_usd: 18, by_purpose: { app: 2.5 }, by_day: {} },
};

describe('AdminPage', () => {
  it('summarises the platform and lists accounts with their controls', async () => {
    let suspended = '';
    server.use(
      http.get('/api/v1/admin/overview', () => HttpResponse.json(overview)),
      http.get('/api/v1/admin/users', () =>
        HttpResponse.json({
          total: 1,
          users: [
            {
              user_id: 'u1',
              full_name: 'Sana Mirza',
              email: 'sana@example.com',
              role: 'CITIZEN',
              created_at: '2026-11-16T10:00:00Z',
              email_verified: true,
              consent_granted_at: null,
              locked_until: null,
              suspended_at: null,
              documents: 2,
              questions: 5,
              last_seen_at: null,
            },
          ],
        }),
      ),
      http.post('/api/v1/admin/users/u1/suspend', () => {
        suspended = 'u1';
        return HttpResponse.json({
          user_id: 'u1',
          role: 'CITIZEN',
          locked_until: null,
          suspended_at: '2026-11-16T10:00:00Z',
        });
      }),
    );
    const overviewPage = renderAtRoute('/admin', <OverviewSection />);

    expect(await screen.findByText('6')).toBeInTheDocument();
    expect(screen.getByText('5 answered with verified law')).toBeInTheDocument();
    // Each headline tile opens its own detailed page.
    for (const [name, href] of [
      [/^Accounts:/, '/admin/accounts'],
      [/^Tax questions:/, '/admin/questions'],
      [/^Documents:/, '/admin/documents'],
      [/^Reconciliations:/, '/admin/reconciliations'],
    ] as const) {
      expect(screen.getByRole('link', { name })).toHaveAttribute('href', href);
    }
    overviewPage.unmount();

    renderAtRoute('/admin/users', <UsersSection />);
    await userEvent.click(await screen.findByRole('button', { name: 'Suspend' }));

    expect(suspended).toBe('u1');
  });
});
