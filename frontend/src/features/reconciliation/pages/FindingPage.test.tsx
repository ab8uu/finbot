import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import {
  aFinding,
  aFindingDetail,
  aRecord,
  COPY_ID,
  FINDING_ID,
  RECORD_ID,
  RUN_ID,
} from '../../../test/reconciliationFixtures';
import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { FindingPage } from './FindingPage';

const FINDING_URL = `/api/v1/findings/${FINDING_ID}`;

function renderPage() {
  return renderAtRoute('/findings/:findingId', <FindingPage />, {
    at: `/findings/${FINDING_ID}`,
    routes: [{ path: '/reconciliation/:runId', element: <p>back at the report</p> }],
  });
}

function serve(detail = aFindingDetail()) {
  server.use(
    http.get(FINDING_URL, () => HttpResponse.json(detail)),
    http.get(`/api/v1/reconciliation-runs/${RUN_ID}`, () => HttpResponse.json({})),
  );
}

describe('FindingPage', () => {
  it('shows the certificate and the records side by side', async () => {
    serve();

    renderPage();

    const amountRow = await screen.findByRole('row', {
      name: /Amount Rs 261,166.00 Rs 251,166.00/,
    });
    expect(amountRow).toBeInTheDocument();
    const records = screen.getByRole('table', { name: 'Records compared' });
    expect(within(records).getByText('SAL-2026-03')).toBeInTheDocument();
    expect(
      screen.getByText(
        'Salary certificate, tax year 2026. Employer: Zarnab Textile Mills (Private) Limited',
      ),
    ).toBeVisible();
  });

  it('shows the explanation and how the record was paired', async () => {
    serve();

    renderPage();

    expect(await screen.findByText(/Rs 10,000.00 less than the certified net pay/)).toBeVisible();
    expect(
      screen.getByText('Paired by fuzzy name match, score 89% (matched at 85%).'),
    ).toBeVisible();
  });

  it('labels a finding without an explanation and still shows the comparison', async () => {
    serve(aFindingDetail({ finding: aFinding({ explanation: null, explained: false }) }));

    renderPage();

    expect(await screen.findByText(/Unexplained: the supporting evidence/)).toBeVisible();
    expect(screen.getByRole('row', { name: /Amount Rs 261,166.00 Rs 251,166.00/ })).toBeVisible();
  });

  it('accepts a finding only with a reason', async () => {
    let sent: unknown = null;
    serve();
    server.use(
      http.post(`${FINDING_URL}/acceptance`, async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(aFinding({ resolution_status: 'ACCEPTED' }));
      }),
    );
    const user = userEvent.setup();
    renderPage();

    const accept = await screen.findByRole('button', { name: 'Accept with this reason' });
    expect(accept).toBeDisabled();
    await user.type(screen.getByLabelText('Why is it expected?'), 'Arrears paid in April.');
    await user.click(accept);

    expect(await screen.findByText('back at the report')).toBeInTheDocument();
    expect(sent).toEqual({ reason: 'Arrears paid in April.' });
  });

  it('escalates, saying that no professional is contacted', async () => {
    let escalated = false;
    serve();
    server.use(
      http.post(`${FINDING_URL}/escalation`, () => {
        escalated = true;
        return HttpResponse.json(aFinding({ resolution_status: 'ESCALATED' }));
      }),
    );
    const user = userEvent.setup();
    renderPage();

    expect(await screen.findByText(/no professional is contacted/)).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Escalate this finding' }));

    expect(await screen.findByText('back at the report')).toBeInTheDocument();
    expect(escalated).toBe(true);
  });

  it('resolves an amount by correcting the record', async () => {
    let sent: unknown = null;
    serve();
    server.use(
      http.post(`${FINDING_URL}/resolution`, async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(aFinding({ resolution_status: 'RESOLVED' }));
      }),
    );
    const user = userEvent.setup();
    renderPage();

    const amount = await screen.findByLabelText(/Corrected amount for the record of/);
    await user.clear(amount);
    await user.type(amount, '261166.00');
    await user.click(screen.getByRole('button', { name: 'Save correction and re-check' }));

    expect(await screen.findByText('back at the report')).toBeInTheDocument();
    expect(sent).toEqual({ record_id: RECORD_ID, amount: '261166.00' });
  });

  it('resolves a duplicate by removing the extra copy', async () => {
    let sent: unknown = null;
    serve(
      aFindingDetail({
        finding: aFinding({ finding_type: 'DUPLICATE', record_ids: [RECORD_ID, COPY_ID] }),
        records: [aRecord(), aRecord({ record_id: COPY_ID, row_number: 30 })],
      }),
    );
    server.use(
      http.post(`${FINDING_URL}/resolution`, async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(aFinding({ resolution_status: 'RESOLVED' }));
      }),
    );
    const user = userEvent.setup();
    renderPage();

    await user.click(await screen.findByRole('button', { name: /Remove the copy in row 30/ }));

    expect(await screen.findByText('back at the report')).toBeInTheDocument();
    expect(sent).toEqual({ record_id: COPY_ID, remove: true });
  });

  it('offers no correction for a finding a record cannot clear', async () => {
    serve(aFindingDetail({ finding: aFinding({ finding_type: 'MISSING', resolvable: false }) }));

    renderPage();

    await screen.findByRole('button', { name: 'Escalate this finding' });
    expect(screen.queryByText('Resolve: correct the record')).not.toBeInTheDocument();
  });

  it('shows a decision already recorded instead of the actions', async () => {
    serve(
      aFindingDetail({
        finding: aFinding({ resolution_status: 'ACCEPTED', resolution_reason: 'Arrears.' }),
      }),
    );

    renderPage();

    expect(
      await screen.findByText('Decision recorded: Accepted as expected - Arrears..'),
    ).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Escalate this finding' })).not.toBeInTheDocument();
  });

  it('shows a finding that does not exist', async () => {
    server.use(
      http.get(FINDING_URL, () =>
        HttpResponse.json(
          { type: 'x', title: 'x', status: 404, code: 'finding.not_found' },
          { status: 404 },
        ),
      ),
    );

    renderPage();

    expect(await screen.findByText('This finding does not exist.')).toBeVisible();
  });
});
