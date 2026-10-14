import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { aDocument } from '../../../test/documentFixtures';
import {
  anImport,
  aRun,
  DOCUMENT_ID,
  IMPORT_ID,
  RUN_ID,
} from '../../../test/reconciliationFixtures';
import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { ReconciliationPage } from './ReconciliationPage';

const RUNS_URL = '/api/v1/reconciliation-runs';

function serve({
  documents = [aDocument({ document_id: DOCUMENT_ID, status: 'EXTRACTED' })],
  imports = [anImport()],
  runs = [aRun()],
} = {}) {
  server.use(
    http.get('/api/v1/documents', () => HttpResponse.json(documents)),
    http.get('/api/v1/transaction-imports', () => HttpResponse.json(imports)),
    http.get(RUNS_URL, () => HttpResponse.json(runs)),
  );
}

function renderPage() {
  return renderAtRoute('/reconciliation', <ReconciliationPage />, {
    routes: [{ path: '/reconciliation/:runId', element: <p>report page</p> }],
  });
}

describe('ReconciliationPage', () => {
  it('offers only confirmed certificates and finished imports', async () => {
    serve({
      documents: [
        aDocument({ document_id: DOCUMENT_ID, status: 'EXTRACTED' }),
        aDocument({ document_id: 'other', status: 'NEEDS_REVIEW', tax_year: 2025 }),
      ],
      imports: [
        anImport(),
        anImport({ import_id: 'pending', status: 'AWAITING_MAPPING', source_filename: 'new.csv' }),
      ],
    });

    renderPage();

    expect(await screen.findByLabelText('Salary certificate, tax year 2026')).toBeInTheDocument();
    expect(screen.queryByLabelText('Salary certificate, tax year 2025')).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/new\.csv/)).not.toBeInTheDocument();
  });

  it('explains what is missing before a run is possible', async () => {
    serve({ imports: [] });

    renderPage();

    expect(await screen.findByRole('link', { name: 'Import a statement' })).toBeVisible();
  });

  it('sends the chosen certificates, record sets and thresholds, then opens the report', async () => {
    let sent: unknown = null;
    serve({ runs: [] });
    server.use(
      http.post(RUNS_URL, async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(aRun({ status: 'QUEUED' }), { status: 202 });
      }),
    );
    const user = userEvent.setup();
    renderPage();

    await user.click(await screen.findByLabelText('Salary certificate, tax year 2026'));
    await user.click(screen.getByLabelText('statement.csv (34 records)'));
    await user.click(screen.getByRole('button', { name: 'Run reconciliation' }));

    expect(await screen.findByText('report page')).toBeInTheDocument();
    expect(sent).toEqual({
      document_ids: [DOCUMENT_ID],
      import_ids: [IMPORT_ID],
      thresholds: { match_threshold: 0.85, probable_threshold: 0.6, amount_tolerance: 0.1 },
    });
  });

  it('shows why the server refused a choice', async () => {
    serve();
    server.use(
      http.post(RUNS_URL, () =>
        HttpResponse.json(
          {
            type: 'x',
            title: 'x',
            status: 422,
            code: 'request.validation_failed',
            errors: [{ location: ['body', 'document_ids'], message: 'm', type: 'required' }],
          },
          { status: 422 },
        ),
      ),
    );
    const user = userEvent.setup();
    renderPage();

    await user.click(await screen.findByRole('button', { name: 'Run reconciliation' }));

    expect(await screen.findByText('This field is required.')).toBeInTheDocument();
  });

  it('lists past runs with their findings', async () => {
    serve();

    renderPage();

    const link = await screen.findByRole('link', { name: /2026/ });
    expect(link).toHaveAttribute('href', `/reconciliation/${RUN_ID}`);
    expect(screen.getByText('Report ready')).toBeInTheDocument();
  });

  it('says when there are no runs yet', async () => {
    serve({ runs: [] });

    renderPage();

    expect(await screen.findByText('You have not run a reconciliation yet.')).toBeVisible();
  });
});
