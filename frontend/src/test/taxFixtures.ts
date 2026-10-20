// Server-shaped question and calculation bodies for MSW handlers.
import type { components } from '../shared/lib/apiTypes';

type Schemas = components['schemas'];

export const QUERY_ID = '1b2c3d4e-5f60-4718-8293-a4b5c6d7e8f9';
export const CONVERSATION_ID = '2c3d4e5f-6071-4829-93a4-b5c6d7e8f901';
export const CALCULATION_ID = '3d4e5f60-7182-493a-a4b5-c6d7e8f90123';
export const DISCLAIMER =
  'FinBot gives decision support, not legal or tax advice. Check important decisions with a qualified tax professional.';

export function anEvidence(overrides: Partial<Schemas['EvidenceResponse']> = {}) {
  return {
    evidence_id: '4e5f6071-8293-4a4b-b5c6-d7e8f9012345',
    source_title: 'Income Tax Ordinance, 2001',
    section_ref: 'Section 149(1)',
    effective_date: '2025-07-01',
    source_url: 'https://download1.fbr.gov.pk/Docs/ITO2001.pdf',
    snippet: 'Every person responsible for paying salary to an employee shall deduct tax.',
    ...overrides,
  } satisfies Schemas['EvidenceResponse'];
}

export function aQuestion(
  overrides: Partial<Schemas['QuestionResponse']> = {},
): Schemas['QuestionResponse'] {
  return {
    query_id: QUERY_ID,
    conversation_id: CONVERSATION_ID,
    status: 'COMPLETED',
    question: 'Who deducts the tax on my salary?',
    outcome: 'ANSWERED',
    asked_at: '2026-10-20T09:00:00Z',
    language: 'EN',
    tax_year: 2026,
    support_status: 'SUPPORTED',
    answer: 'Your employer deducts it when paying your salary.',
    confidence: 1,
    effective_date: '2026-06-30',
    effective_date_source: 'SELECTED_TAX_YEAR',
    retrieval_mode: 'FULL',
    citations: [anEvidence()],
    evidence: [],
    case_summary: null,
    calculation_offer: null,
    completed_at: '2026-10-20T09:00:09Z',
    failure_reason: null,
    disclaimer: DISCLAIMER,
    ...overrides,
  };
}

export function aCalculationType(
  overrides: Partial<Schemas['CalculationTypeResponse']> = {},
): Schemas['CalculationTypeResponse'] {
  return {
    rule_id: 'salary_tax',
    title: 'Income tax on the salary of a salaried individual',
    tax_years: [2026, 2027],
    inputs: [
      {
        name: 'taxable_income',
        kind: 'money',
        required: true,
        label: 'Taxable income for the tax year (Rs.)',
        prefill: null,
      },
      {
        name: 'salary_exceeds_75_percent',
        kind: 'yes_no',
        required: true,
        label: 'Is your salary more than 75% of your taxable income?',
        prefill: null,
      },
      {
        name: 'tax_already_deducted',
        kind: 'money',
        required: false,
        label: 'Tax already deducted by your employer (Rs.)',
        prefill: null,
      },
    ],
    prefill_document_id: null,
    ...overrides,
  };
}

export function aCalculation(
  overrides: Partial<Schemas['CalculationResponse']> = {},
): Schemas['CalculationResponse'] {
  return {
    calculation_id: CALCULATION_ID,
    status: 'COMPLETED',
    rule_id: 'salary_tax',
    tax_year: 2026,
    outcome: 'CALCULATED',
    result: '466000.00',
    requested_at: '2026-10-20T09:00:00Z',
    rule_version: 'ty2026_v1',
    effective_date: '2026-06-30',
    inputs: { taxable_income: '3600000', salary_exceeds_75_percent: 'yes' },
    balance: null,
    steps: [
      { description: 'Taxable income (2026)', amount: '3600000.00' },
      { description: 'Income tax for the year', amount: '466000.00' },
    ],
    explanation: 'The salaried table gives Rs. 346,000 plus 30% above Rs. 3,200,000.',
    citations: [anEvidence({ section_ref: 'First Schedule, Part I, Division I, clause (2)' })],
    case_summary: null,
    completed_at: '2026-10-20T09:00:05Z',
    failure_reason: null,
    disclaimer: DISCLAIMER,
    ...overrides,
  };
}
