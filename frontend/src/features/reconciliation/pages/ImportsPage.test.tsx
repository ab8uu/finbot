import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { anImport, aPreview, IMPORT_ID } from '../../../test/reconciliationFixtures';
import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { ImportsPage } from './ImportsPage';

const IMPORTS_URL = '/api/v1/transaction-imports';

function csv(name = 'statement.csv', size = 512): File {
  return new File([new Uint8Array(size)], name, { type: 'text/csv' });
}

function renderPage() {
  return renderAtRoute('/transactions', <ImportsPage />, {
    routes: [{ path: '/transactions/:importId', element: <p>mapping step</p> }],
  });
}

describe('ImportsPage', () => {
  it('lists imports with their state and counts', async () => {
    server.use(http.get(IMPORTS_URL, () => HttpResponse.json([anImport()])));

    renderPage();

    expect(await screen.findByRole('link', { name: 'statement.csv' })).toHaveAttribute(
      'href',
      `/transactions/${IMPORT_ID}`,
    );
    expect(screen.getByText('34 of 36')).toBeInTheDocument();
  });

  it('says when nothing has been imported', async () => {
    server.use(http.get(IMPORTS_URL, () => HttpResponse.json([])));

    renderPage();

    expect(await screen.findByText('You have not imported any records yet.')).toBeVisible();
  });

  it('shows a failure to load', async () => {
    server.use(
      http.get(IMPORTS_URL, () =>
        HttpResponse.json(
          { type: 'x', title: 'x', status: 503, code: 'service.unavailable' },
          { status: 503 },
        ),
      ),
    );

    renderPage();

    expect(await screen.findByText(/temporarily unavailable/)).toBeInTheDocument();
  });

  it('sends the file itself with its name, then opens the mapping step', async () => {
    let received: { filename: string | null; contentType: string | null } | null = null;
    server.use(
      http.get(IMPORTS_URL, () => HttpResponse.json([])),
      http.post(IMPORTS_URL, ({ request }) => {
        received = {
          filename: new URL(request.url).searchParams.get('filename'),
          contentType: request.headers.get('content-type'),
        };
        return HttpResponse.json(aPreview(), { status: 201 });
      }),
    );
    const user = userEvent.setup();
    renderPage();

    await user.upload(screen.getByLabelText('Record file'), csv());
    await user.click(screen.getByRole('button', { name: 'Upload' }));

    expect(await screen.findByText('mapping step')).toBeInTheDocument();
    expect(received).toEqual({ filename: 'statement.csv', contentType: 'text/csv' });
  });

  it('names the row and column of an unreadable file', async () => {
    server.use(
      http.get(IMPORTS_URL, () => HttpResponse.json([])),
      http.post(IMPORTS_URL, () =>
        HttpResponse.json(
          {
            type: 'x',
            title: 'x',
            status: 422,
            code: 'transactions.unreadable_file',
            errors: [
              { location: ['body'], message: 'm', type: 'cell_outside_columns', row: 3, column: 6 },
            ],
          },
          { status: 422 },
        ),
      ),
    );
    const user = userEvent.setup();
    renderPage();

    await user.upload(screen.getByLabelText('Record file'), csv());
    await user.click(screen.getByRole('button', { name: 'Upload' }));

    expect(
      await screen.findByText(/\(row 3, column 6\)\. Nothing was imported\./),
    ).toBeInTheDocument();
  });

  it('refuses a file that is not CSV, XLSX or JSON before sending it', async () => {
    server.use(http.get(IMPORTS_URL, () => HttpResponse.json([])));
    const user = userEvent.setup({ applyAccept: false });
    renderPage();

    await user.upload(screen.getByLabelText('Record file'), csv('notes.txt'));
    await user.click(screen.getByRole('button', { name: 'Upload' }));

    expect(await screen.findByText('Import a CSV, XLSX or JSON file.')).toBeInTheDocument();
  });

  it('points to the profile when consent is missing', async () => {
    server.use(
      http.get(IMPORTS_URL, () => HttpResponse.json([])),
      http.post(IMPORTS_URL, () =>
        HttpResponse.json(
          { type: 'x', title: 'x', status: 403, code: 'consent.required' },
          { status: 403 },
        ),
      ),
    );
    const user = userEvent.setup();
    renderPage();

    await user.upload(screen.getByLabelText('Record file'), csv());
    await user.click(screen.getByRole('button', { name: 'Upload' }));

    expect(await screen.findByRole('link', { name: 'Give consent in your profile' })).toBeVisible();
  });
});
