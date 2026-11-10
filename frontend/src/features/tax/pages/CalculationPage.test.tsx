import { screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { aCalculation, CALCULATION_ID, DISCLAIMER } from '../../../test/taxFixtures';
import { CalculationPage } from './CalculationPage';

const CALCULATION_URL = `/api/v1/tax-calculations/${CALCULATION_ID}`;

function renderPage() {
  return renderAtRoute('/calculations/:calculationId', <CalculationPage />, {
    at: `/calculations/${CALCULATION_ID}`,
  });
}

describe('CalculationPage', () => {
  it('shows the result, its steps, the rule version, the explanation and the provisions', async () => {
    server.use(http.get(CALCULATION_URL, () => HttpResponse.json(aCalculation())));

    renderPage();

    expect(
      await screen.findByText('Income tax for tax year 2026: Rs 466,000.00'),
    ).toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'How it was calculated' })).toBeInTheDocument();
    expect(
      screen.getByText(/version ty2026_v1, applying the law as it stood on 2026-06-30/),
    ).toBeInTheDocument();
    expect(screen.getByText(/346,000 plus 30%/)).toBeInTheDocument();
    expect(screen.getByRole('list', { name: 'Provisions applied' })).toBeInTheDocument();
    expect(screen.getByText(DISCLAIMER)).toBeInTheDocument();
    expect(
      screen.getByRole('link', { name: 'Change the inputs and calculate again' }),
    ).toHaveAttribute('href', '/calculate?tax_year=2026&taxable_income=3600000&salaried=yes');
  });

  it('shows an unexplained figure without any explanation, and the balance', async () => {
    server.use(
      http.get(CALCULATION_URL, () =>
        HttpResponse.json(
          aCalculation({ outcome: 'UNEXPLAINED', explanation: null, balance: '-34000.00' }),
        ),
      ),
    );

    renderPage();

    expect(await screen.findByText(/An explanation could not be verified/)).toBeInTheDocument();
    expect(
      screen.getByText('Refundable after tax already deducted: Rs 34,000.00'),
    ).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Why' })).not.toBeInTheDocument();
  });

  it('explains a declined calculation', async () => {
    server.use(
      http.get(CALCULATION_URL, () =>
        HttpResponse.json(
          aCalculation({
            outcome: 'DECLINED',
            result: null,
            rule_version: null,
            steps: [],
            explanation: null,
            case_summary: { reason: 'unsupported_scenario' },
          }),
        ),
      ),
    );

    renderPage();

    expect(await screen.findByText('Not calculated')).toBeInTheDocument();
    expect(screen.getByText(/only for salaried individuals/)).toBeInTheDocument();
  });

  it('says it is still working', async () => {
    server.use(
      http.get(CALCULATION_URL, () =>
        HttpResponse.json(aCalculation({ status: 'RUNNING', outcome: null })),
      ),
    );

    renderPage();

    expect(
      await screen.findByText('Reading the law and checking every claim…'),
    ).toBeInTheDocument();
  });
});
