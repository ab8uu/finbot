import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { anImport, aPreview, IMPORT_ID } from '../../../test/reconciliationFixtures';
import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { mappingProblem } from '../components/MappingForm';
import { ImportPage } from './ImportPage';

const IMPORT_URL = `/api/v1/transaction-imports/${IMPORT_ID}`;

function renderPage() {
  return renderAtRoute('/transactions/:importId', <ImportPage />, {
    at: `/transactions/${IMPORT_ID}`,
  });
}

function serveAwaitingMapping(preview = aPreview()) {
  server.use(
    http.get(IMPORT_URL, () => HttpResponse.json(preview.transaction_import)),
    http.get(`${IMPORT_URL}/preview`, () => HttpResponse.json(preview)),
  );
}

describe('ImportPage', () => {
  it('shows the first rows beside the proposed columns', async () => {
    serveAwaitingMapping();

    renderPage();

    expect(await screen.findByText('SALARY CREDIT ZARNAB')).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: 'Amount (required)' })).toHaveValue('Amount (PKR)');
  });

  it('says when the columns come from a previous import', async () => {
    serveAwaitingMapping(aPreview({ proposal_source: 'PREVIOUS_IMPORT' }));

    renderPage();

    expect(await screen.findByText(/previous import with the same layout/)).toBeInTheDocument();
  });

  it('sends the confirmed mapping, leaving out fields not in the file', async () => {
    let sent: unknown = null;
    serveAwaitingMapping();
    server.use(
      http.put(`${IMPORT_URL}/mapping`, async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(anImport({ status: 'IMPORTING' }), { status: 202 });
      }),
    );
    const user = userEvent.setup();
    renderPage();

    await user.selectOptions(
      await screen.findByRole('combobox', { name: 'Reference (optional)' }),
      'Not in this file',
    );
    await user.click(screen.getByRole('button', { name: 'Confirm columns and import' }));

    await screen.findByRole('button', { name: 'Confirm columns and import' });
    expect(sent).toEqual({
      columns: {
        date: 'Transaction Date',
        description: 'Narration',
        counterparty: 'Counterparty',
        amount: 'Amount (PKR)',
      },
      date_format: 'DD/MM/YYYY',
    });
  });

  it('will not import while a required field is unmapped', async () => {
    serveAwaitingMapping();
    const user = userEvent.setup();
    renderPage();

    await user.selectOptions(
      await screen.findByRole('combobox', { name: 'Date (required)' }),
      'Not in this file',
    );
    await user.click(screen.getByRole('button', { name: 'Confirm columns and import' }));

    expect(await screen.findByText('Choose a column for: Date.')).toBeInTheDocument();
  });

  it('shows progress while the rows are stored', async () => {
    server.use(
      http.get(IMPORT_URL, () =>
        HttpResponse.json(anImport({ status: 'IMPORTING', processed_rows: 10, rejected_rows: [] })),
      ),
    );

    renderPage();

    expect(await screen.findByText(/10 of 36 rows checked/)).toBeInTheDocument();
  });

  it('reports the counts and every rejected row with its reason', async () => {
    server.use(http.get(IMPORT_URL, () => HttpResponse.json(anImport())));

    renderPage();

    expect(
      await screen.findByText(/Imported 34 rows; 2 could not be imported/),
    ).toBeInTheDocument();
    expect(
      screen.getByText('Row 4: Date - the date cannot be read in the chosen format'),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'Download the rejected rows to correct them' }),
    ).toBeVisible();
  });

  it('downloads exactly the rejected rows', async () => {
    let downloaded = false;
    server.use(
      http.get(IMPORT_URL, () => HttpResponse.json(anImport())),
      http.get(`${IMPORT_URL}/rejected-rows`, () => {
        downloaded = true;
        return new HttpResponse('Date,Narration\n', { headers: { 'Content-Type': 'text/csv' } });
      }),
    );
    const user = userEvent.setup();
    renderPage();

    await user.click(
      await screen.findByRole('button', { name: 'Download the rejected rows to correct them' }),
    );

    await screen.findByRole('button', { name: 'Download the rejected rows to correct them' });
    expect(downloaded).toBe(true);
  });

  it('says when an upload expired before its columns were confirmed', async () => {
    server.use(http.get(IMPORT_URL, () => HttpResponse.json(anImport({ status: 'EXPIRED' }))));

    renderPage();

    expect(await screen.findByText('Expired before the columns were confirmed.')).toBeVisible();
  });
});

describe('mappingProblem', () => {
  it('refuses one column used for two fields', () => {
    expect(mappingProblem({ date: 'A', description: 'B', amount: 'C', reference: 'C' })).toBe(
      'Each column can be used for one field only.',
    );
  });

  it('accepts a complete mapping', () => {
    expect(mappingProblem({ date: 'A', description: 'B', amount: 'C' })).toBeNull();
  });
});
