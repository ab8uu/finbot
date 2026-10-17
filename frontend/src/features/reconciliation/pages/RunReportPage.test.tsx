import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { aFinding, aReport, aRun, FINDING_ID, RUN_ID } from '../../../test/reconciliationFixtures';
import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { RunReportPage } from './RunReportPage';

const REPORT_URL = `/api/v1/reconciliation-runs/${RUN_ID}`;

function renderPage() {
  return renderAtRoute('/reconciliation/:runId', <RunReportPage />, {
    at: `/reconciliation/${RUN_ID}`,
  });
}

describe('RunReportPage', () => {
  it('says the run is still working', async () => {
    server.use(
      http.get(REPORT_URL, () =>
        HttpResponse.json(aReport({ run: aRun({ status: 'RUNNING' }), findings: [], paired: [] })),
      ),
    );

    renderPage();

    expect(await screen.findByText('Comparing your records…')).toBeInTheDocument();
  });

  it('lists the potential discrepancies with a link to each', async () => {
    server.use(http.get(REPORT_URL, () => HttpResponse.json(aReport())));

    renderPage();

    expect(
      await screen.findByRole('link', { name: 'Amount differs - March 2026' }),
    ).toHaveAttribute('href', `/findings/${FINDING_ID}`);
    expect(screen.getByText('Severity: Medium')).toBeInTheDocument();
  });

  it('shows which record paid each month and how', async () => {
    server.use(http.get(REPORT_URL, () => HttpResponse.json(aReport())));

    renderPage();

    expect(await screen.findByText('Fuzzy name match, score 100%')).toBeInTheDocument();
    expect(screen.getByText('Rs 261,166.00')).toBeInTheDocument();
  });

  it('says when everything matched', async () => {
    server.use(
      http.get(REPORT_URL, () =>
        HttpResponse.json(
          aReport({ run: aRun({ finding_count: 0 }), findings: [], all_matched: true }),
        ),
      ),
    );

    renderPage();

    expect(await screen.findByText(/Every record matched/)).toBeInTheDocument();
  });

  it('labels a report made without semantic matching', async () => {
    server.use(
      http.get(REPORT_URL, () =>
        HttpResponse.json(aReport({ run: aRun({ semantic_available: false }) })),
      ),
    );

    renderPage();

    expect(await screen.findByText(/exact and fuzzy matching only/)).toBeInTheDocument();
  });

  it('explains a run that could not complete', async () => {
    server.use(
      http.get(REPORT_URL, () =>
        HttpResponse.json(
          aReport({
            run: aRun({ status: 'FAILED', failure_reason: 'inputs_unavailable' }),
            findings: [],
          }),
        ),
      ),
    );

    renderPage();

    expect(await screen.findByText(/was discarded or withdrawn/)).toBeInTheDocument();
  });

  it('runs again with new thresholds as a new run', async () => {
    let sent: unknown = null;
    server.use(
      http.get(REPORT_URL, () => HttpResponse.json(aReport())),
      http.post(`${REPORT_URL}/reruns`, async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(aRun({ run_id: 'new-run', status: 'QUEUED' }), { status: 202 });
      }),
      http.get('/api/v1/reconciliation-runs/new-run', () =>
        HttpResponse.json(aReport({ run: aRun({ run_id: 'new-run', status: 'QUEUED' }) })),
      ),
    );
    const user = userEvent.setup();
    const { router } = renderPage();

    await user.click(await screen.findByText('Adjust matching thresholds'));
    const matched = screen.getByLabelText('Matched at or above');
    await user.clear(matched);
    await user.type(matched, '0.9');
    await user.click(screen.getByRole('button', { name: 'Run again' }));

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/reconciliation/new-run');
    });
    expect(sent).toEqual({
      thresholds: { match_threshold: 0.9, probable_threshold: 0.6, amount_tolerance: 0.1 },
    });
  });

  it('shows an unexplained finding as such in the list', async () => {
    server.use(
      http.get(REPORT_URL, () =>
        HttpResponse.json(
          aReport({ findings: [aFinding({ explanation: null, explained: false })] }),
        ),
      ),
    );

    renderPage();

    expect(await screen.findByText(/Unexplained: open it to see the raw comparison/)).toBeVisible();
  });
});
