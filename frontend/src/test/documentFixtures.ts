// Server-shaped document bodies for MSW handlers.
import type { components } from '../shared/lib/apiTypes';

type DocumentSummary = components['schemas']['DocumentResponse'];
type DocumentDetail = components['schemas']['DocumentDetailResponse'];
type DocumentField = components['schemas']['FieldResponse'];

export const DOCUMENT_ID = '7c9e6679-7425-40de-944b-e07fc1f90ae7';

export function aDocument(overrides: Partial<DocumentSummary> = {}): DocumentSummary {
  return {
    document_id: DOCUMENT_ID,
    document_type: 'SALARY_CERTIFICATE',
    tax_year: 2026,
    status: 'NEEDS_REVIEW',
    uploaded_at: '2026-10-13T09:00:00Z',
    page_count: 1,
    confidence_score: 0.47,
    rejection_reason: null,
    ...overrides,
  };
}

export function aField(overrides: Partial<DocumentField> & { name: string }): DocumentField {
  return {
    protection: 'PLAIN',
    original: { text: '1', last_four: null },
    corrected: null,
    confidence: 0.99,
    flagged: false,
    is_confirmed: false,
    issues: [],
    source_region: { page: 1, x: 0.4, y: 0.3, width: 0.1, height: 0.02 },
    ...overrides,
  };
}

export function aDetail(overrides: Partial<DocumentDetail> = {}): DocumentDetail {
  return {
    ...aDocument(),
    fields: [
      aField({ name: 'employee_name', original: { text: 'Areeb Nawaz Khokhar', last_four: null } }),
      aField({
        name: 'employee_cnic',
        protection: 'IDENTIFIER',
        original: { text: null, last_four: '92-5' },
      }),
      aField({
        name: 'total_tax_deducted',
        original: { text: '466000.00', last_four: null },
        confidence: 0.47,
        flagged: true,
        source_region: { page: 1, x: 0.69, y: 0.72, width: 0.07, height: 0.02 },
      }),
      aField({
        name: 'issue_date',
        original: { text: '2026-07-15', last_four: null },
        source_region: null,
      }),
      aField({
        name: 'monthly.2025-07.gross_salary',
        original: { text: '300000.00', last_four: null },
      }),
      aField({
        name: 'monthly.2025-07.tax_deducted',
        original: { text: '38834.00', last_four: null },
      }),
      aField({
        name: 'monthly.2025-07.net_paid',
        original: { text: '261166.00', last_four: null },
      }),
    ],
    ...overrides,
  };
}
