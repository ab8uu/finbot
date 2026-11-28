import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { aDocument } from '../../../test/documentFixtures';
import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { latestCompletedTaxYear } from '../components/UploadForm';
import { DocumentsPage } from './DocumentsPage';

const DOCUMENTS_URL = '/api/v1/documents';

function pdf(name = 'certificate.pdf', size = 1024): File {
  return new File([new Uint8Array(size)], name, { type: 'application/pdf' });
}

function renderPage() {
  return renderAtRoute('/documents', <DocumentsPage />);
}

describe('DocumentsPage', () => {
  it('lists the documents with their state', async () => {
    server.use(http.get(DOCUMENTS_URL, () => HttpResponse.json([aDocument()])));

    renderPage();

    expect(await screen.findByText('Needs your review')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Salary certificate, tax year 2026' })).toHaveAttribute(
      'href',
      `/documents/${aDocument().document_id}`,
    );
  });

  it('says when there is nothing yet', async () => {
    server.use(http.get(DOCUMENTS_URL, () => HttpResponse.json([])));

    renderPage();

    expect(await screen.findByText('You have not uploaded any documents yet.')).toBeVisible();
  });

  it('sends the file itself as the body, with the tax year', async () => {
    let received: { contentType: string | null; year: string | null; size: number } | null = null;
    server.use(
      http.get(DOCUMENTS_URL, () => HttpResponse.json([])),
      http.post(DOCUMENTS_URL, async ({ request }) => {
        const url = new URL(request.url);
        received = {
          contentType: request.headers.get('content-type'),
          year: url.searchParams.get('tax_year'),
          size: (await request.arrayBuffer()).byteLength,
        };
        return HttpResponse.json(aDocument({ status: 'UPLOADED' }), { status: 202 });
      }),
    );
    const user = userEvent.setup();
    renderPage();

    await user.upload(screen.getByLabelText('Document file'), pdf());
    await user.click(screen.getByRole('button', { name: 'Upload' }));

    expect(await screen.findByText(/FinBot is reading it now/)).toBeInTheDocument();
    expect(received).toEqual({
      contentType: 'application/pdf',
      year: String(latestCompletedTaxYear(new Date())),
      size: 1024,
    });
  });

  it('sends the kind of document the user chose', async () => {
    let sentType: string | null = null;
    server.use(
      http.get(DOCUMENTS_URL, () => HttpResponse.json([])),
      http.post(DOCUMENTS_URL, ({ request }) => {
        sentType = new URL(request.url).searchParams.get('document_type');
        return HttpResponse.json(aDocument({ status: 'UPLOADED' }), { status: 202 });
      }),
    );
    const user = userEvent.setup();
    renderPage();

    await user.selectOptions(screen.getByLabelText('Document type'), 'Invoice');
    await user.upload(screen.getByLabelText('Document file'), pdf());
    await user.click(screen.getByRole('button', { name: 'Upload' }));

    expect(await screen.findByText(/FinBot is reading it now/)).toBeInTheDocument();
    expect(sentType).toBe('INVOICE');
  });

  it('refuses a file that is not a PDF, JPEG or PNG before sending it', async () => {
    server.use(http.get(DOCUMENTS_URL, () => HttpResponse.json([])));
    const user = userEvent.setup({ applyAccept: false });
    renderPage();

    await user.upload(
      screen.getByLabelText('Document file'),
      new File(['x'], 'notes.txt', { type: 'text/plain' }),
    );
    await user.click(screen.getByRole('button', { name: 'Upload' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Upload a PDF, JPEG or PNG file.');
  });

  it('refuses a file over 10 MB before sending it', async () => {
    server.use(http.get(DOCUMENTS_URL, () => HttpResponse.json([])));
    const user = userEvent.setup();
    renderPage();

    await user.upload(screen.getByLabelText('Document file'), pdf('big.pdf', 10 * 1024 * 1024 + 1));
    await user.click(screen.getByRole('button', { name: 'Upload' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('larger than 10 MB');
  });

  it('asks for a file before uploading', async () => {
    server.use(http.get(DOCUMENTS_URL, () => HttpResponse.json([])));
    const user = userEvent.setup();
    renderPage();

    await user.click(screen.getByRole('button', { name: 'Upload' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Choose the document');
  });

  it('points to the profile when consent is missing', async () => {
    server.use(
      http.get(DOCUMENTS_URL, () => HttpResponse.json([])),
      http.post(DOCUMENTS_URL, () =>
        HttpResponse.json({ status: 403, code: 'consent.required' }, { status: 403 }),
      ),
    );
    const user = userEvent.setup();
    renderPage();

    await user.upload(screen.getByLabelText('Document file'), pdf());
    await user.click(screen.getByRole('button', { name: 'Upload' }));

    expect(
      await screen.findByRole('link', { name: 'Give consent in your profile' }),
    ).toHaveAttribute('href', '/profile?tab=privacy');
  });

  it('keeps checking while a document is being read', async () => {
    let calls = 0;
    server.use(
      http.get(DOCUMENTS_URL, () => {
        calls += 1;
        return HttpResponse.json([aDocument({ status: calls === 1 ? 'MASKED' : 'NEEDS_REVIEW' })]);
      }),
    );

    renderPage();

    expect(await screen.findByText('Reading')).toBeInTheDocument();
    expect(await screen.findByText('Needs your review', {}, { timeout: 4000 })).toBeVisible();
  });
});

describe('latestCompletedTaxYear', () => {
  it.each([
    ['2026-10-13', 2026],
    ['2026-06-30', 2025],
    ['2026-07-01', 2026],
  ])('on %s is %i', (day, year) => {
    expect(latestCompletedTaxYear(new Date(`${day}T12:00:00`))).toBe(year);
  });
});
