import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { aCalculation, aCalculationType, CALCULATION_ID } from '../../../test/taxFixtures';
import { CalculatePage } from './CalculatePage';

const TYPES_URL = '/api/v1/tax-calculation-types';
const CALCULATIONS_URL = '/api/v1/tax-calculations';
const DOCUMENT_ID = '7c9e6679-7425-40de-944b-e07fc1f90ae7';

function prefilled() {
  const kind = aCalculationType({ prefill_document_id: DOCUMENT_ID });
  return {
    ...kind,
    inputs: kind.inputs.map((input) =>
      input.name === 'taxable_income'
        ? { ...input, prefill: '3600000.00' }
        : input.name === 'tax_already_deducted'
          ? { ...input, prefill: '466000.00' }
          : input,
    ),
  };
}

describe('CalculatePage', () => {
  it('pre-fills the latest year from a confirmed certificate and requests the calculation', async () => {
    let sent: unknown;
    const years: (string | null)[] = [];
    server.use(
      http.get(TYPES_URL, ({ request }) => {
        const year = new URL(request.url).searchParams.get('tax_year');
        years.push(year);
        return HttpResponse.json([year === null ? aCalculationType() : prefilled()]);
      }),
      http.post(CALCULATIONS_URL, async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(aCalculation({ status: 'QUEUED' }), { status: 202 });
      }),
    );
    const { router } = renderAtRoute('/calculate', <CalculatePage />, {
      routes: [{ path: '/calculations/:calculationId', element: <p>result</p> }],
    });

    expect(await screen.findByText(/Pre-filled from your confirmed salary/)).toBeInTheDocument();
    expect(screen.getByLabelText('Taxable income for the tax year (Rs.)')).toHaveValue(
      '3600000.00',
    );
    await userEvent.click(screen.getByRole('button', { name: 'Calculate' }));

    await waitFor(() => {
      expect(router.state.location.pathname).toBe(`/calculations/${CALCULATION_ID}`);
    });
    expect(years).toContain('2027');
    expect(sent).toEqual({
      rule_id: 'salary_tax',
      tax_year: 2027,
      taxable_income: '3600000.00',
      salary_exceeds_75_percent: true,
      tax_already_deducted: '466000.00',
    });
  });

  it('starts from the inputs in the address when changing a calculation', async () => {
    server.use(http.get(TYPES_URL, () => HttpResponse.json([aCalculationType()])));

    renderAtRoute('/calculate', <CalculatePage />, {
      at: '/calculate?tax_year=2026&taxable_income=1200000&salaried=no',
    });

    expect(await screen.findByLabelText('Taxable income for the tax year (Rs.)')).toHaveValue(
      '1200000',
    );
    expect(screen.getByLabelText('Tax year')).toHaveValue('2026');
    expect(screen.getByRole('radio', { name: 'No' })).toBeChecked();
  });

  it('shows a refused input next to its field', async () => {
    server.use(
      http.get(TYPES_URL, () => HttpResponse.json([aCalculationType()])),
      http.post(CALCULATIONS_URL, () =>
        HttpResponse.json(
          {
            type: 'urn:finbot:problem:request.validation_failed',
            title: 'Unprocessable',
            status: 422,
            code: 'request.validation_failed',
            errors: [
              { location: ['body', 'taxable_income'], message: 'negative', type: 'negative' },
            ],
          },
          { status: 422, headers: { 'Content-Type': 'application/problem+json' } },
        ),
      ),
    );
    renderAtRoute('/calculate', <CalculatePage />);

    await userEvent.type(
      await screen.findByLabelText('Taxable income for the tax year (Rs.)'),
      '-1',
    );
    await userEvent.click(screen.getByRole('button', { name: 'Calculate' }));

    expect(await screen.findByText('Enter an amount of zero or more.')).toBeInTheDocument();
    expect(screen.getByLabelText('Taxable income for the tax year (Rs.)')).toHaveAttribute(
      'aria-invalid',
      'true',
    );
  });
});
