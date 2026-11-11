import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { aDetail, aDocument, DOCUMENT_ID } from '../../../test/documentFixtures';
import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { DocumentReviewPage } from './DocumentReviewPage';

const DETAIL_URL = `/api/v1/documents/${DOCUMENT_ID}`;
const PAGE_URL = `${DETAIL_URL}/pages/1`;

function serve(detail = aDetail()) {
  server.use(
    http.get(DETAIL_URL, () => HttpResponse.json(detail)),
    http.get(
      PAGE_URL,
      () =>
        new HttpResponse(new Uint8Array([137, 80, 78, 71]), {
          headers: { 'Content-Type': 'image/png' },
        }),
    ),
  );
}

function renderPage() {
  return renderAtRoute('/documents/:documentId', <DocumentReviewPage />, {
    at: `/documents/${DOCUMENT_ID}`,
    routes: [{ path: '/documents', element: <p>documents list</p> }],
  });
}

describe('DocumentReviewPage', () => {
  it('imports a confirmed statement’s transactions and opens the mapping step', async () => {
    serve(aDetail({ document_type: 'BANK_STATEMENT', status: 'EXTRACTED' }));
    server.use(
      http.post(`/api/v1/transaction-imports/from-document/${DOCUMENT_ID}`, () =>
        HttpResponse.json(
          { transaction_import: { import_id: 'imp-1' }, rows: [], proposal: {} },
          { status: 201 },
        ),
      ),
    );
    const { router } = renderAtRoute('/documents/:documentId', <DocumentReviewPage />, {
      at: `/documents/${DOCUMENT_ID}`,
      routes: [{ path: '/transactions/:importId', element: <p>mapping</p> }],
    });

    await userEvent.click(await screen.findByRole('button', { name: 'Import these transactions' }));

    expect(await screen.findByText('mapping')).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/transactions/imp-1');
  });

  it('says how many values need attention', async () => {
    serve();

    renderPage();

    expect(await screen.findByText(/1 value need your attention/)).toBeInTheDocument();
  });

  it('shows an identifier only by its last four characters', async () => {
    serve();

    renderPage();

    expect(await screen.findByRole('button', { name: 'CNIC: •••• 92-5' })).toBeInTheDocument();
  });

  it('shows the monthly figures as a table', async () => {
    serve();

    renderPage();

    const row = await screen.findByRole('row', { name: /July 2025/ });
    expect(within(row).getByText('Rs 300,000')).toBeInTheDocument();
  });

  it('opens on the flagged value, shown beside its region of the page', async () => {
    serve();

    renderPage();

    expect(await screen.findByRole('heading', { name: 'Total tax deducted' })).toBeVisible();
    expect(await screen.findByRole('img', { name: 'Page 1 of the document' })).toBeVisible();
    expect(screen.getByTestId('source-region')).toHaveStyle({ left: '69%', top: '72%' });
  });

  it('still lets a value without layout data be corrected', async () => {
    serve();
    const user = userEvent.setup();
    renderPage();

    await user.click(await screen.findByRole('button', { name: /Date of issue/ }));

    expect(screen.getByText(/could not record where this value is/)).toBeVisible();
    expect(screen.getByLabelText('Correct value')).toHaveValue('2026-07-15');
  });

  it('checks a value, keeps it as a correction and confirms with it', async () => {
    serve();
    let confirmed: unknown = null;
    server.use(
      http.post(`${DETAIL_URL}/field-checks`, () =>
        HttpResponse.json({ field_name: 'total_tax_deducted', canonical: '466500.00', issues: [] }),
      ),
      http.post(`${DETAIL_URL}/confirmation`, async ({ request }) => {
        confirmed = await request.json();
        return HttpResponse.json(aDocument({ status: 'EXTRACTED' }));
      }),
    );
    const user = userEvent.setup();
    renderPage();

    const input = await screen.findByLabelText('Correct value');
    await user.clear(input);
    await user.type(input, '466,500');
    await user.click(screen.getByRole('button', { name: 'Check value' }));
    expect(await screen.findByText('Accepted as 466500.00.')).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Use this value' }));
    await user.click(screen.getByRole('button', { name: 'Confirm the record with 1 correction' }));

    expect(await screen.findByText('The record has been confirmed.')).toBeVisible();
    expect(confirmed).toEqual({ corrections: { total_tax_deducted: '466,500' } });
  });

  it('explains a value the rules refuse and does not let it be used', async () => {
    serve();
    server.use(
      http.post(`${DETAIL_URL}/field-checks`, () =>
        HttpResponse.json({
          field_name: 'total_tax_deducted',
          canonical: null,
          issues: [{ code: 'invalid_amount', severity: 'ERROR' }],
        }),
      ),
    );
    const user = userEvent.setup();
    renderPage();

    await user.click(await screen.findByRole('button', { name: 'Check value' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Enter an amount in rupees');
    expect(screen.getByRole('button', { name: 'Use this value' })).toBeDisabled();
  });

  it('a correction can be undone before confirming', async () => {
    serve();
    server.use(
      http.post(`${DETAIL_URL}/field-checks`, () =>
        HttpResponse.json({ field_name: 'total_tax_deducted', canonical: '466000.00', issues: [] }),
      ),
    );
    const user = userEvent.setup();
    renderPage();

    await user.click(await screen.findByRole('button', { name: 'Check value' }));
    await user.click(await screen.findByRole('button', { name: 'Use this value' }));
    await user.click(screen.getByRole('button', { name: 'Undo correction' }));

    expect(screen.getByRole('button', { name: 'Confirm the record' })).toBeVisible();
  });

  it('explains why confirmation was refused', async () => {
    serve();
    server.use(
      http.post(`${DETAIL_URL}/confirmation`, () =>
        HttpResponse.json({ status: 422, code: 'document.fields_invalid' }, { status: 422 }),
      ),
    );
    const user = userEvent.setup();
    renderPage();

    await user.click(await screen.findByRole('button', { name: 'Confirm the record' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('still missing or invalid');
  });

  it('names the field whose correction was refused', async () => {
    serve();
    server.use(
      http.post(`${DETAIL_URL}/confirmation`, () =>
        HttpResponse.json(
          {
            status: 422,
            code: 'request.validation_failed',
            errors: [{ location: ['body', 'issue_date'], message: 'x', type: 'invalid_date' }],
          },
          { status: 422 },
        ),
      ),
    );
    const user = userEvent.setup();
    renderPage();

    await user.click(await screen.findByRole('button', { name: 'Confirm the record' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Date of issue: Enter a date such as 15-07-2026.',
    );
  });

  it('says why a document could not be read', async () => {
    serve(aDetail({ status: 'REJECTED', rejection_reason: 'image_quality_too_low', fields: [] }));

    renderPage();

    expect(await screen.findByRole('alert')).toHaveTextContent('upload a clearer copy');
  });

  it('waits while the document is being read', async () => {
    serve(aDetail({ status: 'EXTRACTING', fields: [] }));

    renderPage();

    expect(await screen.findByText(/FinBot is reading this document/)).toBeVisible();
  });

  it('discards after confirmation and returns to the list', async () => {
    serve();
    server.use(http.delete(DETAIL_URL, () => new HttpResponse(null, { status: 204 })));
    const user = userEvent.setup();
    renderPage();

    await user.click(await screen.findByRole('button', { name: 'Discard document…' }));
    await user.click(screen.getByRole('button', { name: 'Discard' }));

    expect(await screen.findByText('documents list')).toBeInTheDocument();
  });

  it('keeps the document when discarding is called off', async () => {
    serve();
    const user = userEvent.setup();
    renderPage();

    await user.click(await screen.findByRole('button', { name: 'Discard document…' }));
    await user.click(screen.getByRole('button', { name: 'Keep it' }));

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument();
  });
});
