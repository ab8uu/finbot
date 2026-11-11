// Server-shaped import, run and finding bodies for MSW handlers.
import type { components } from '../shared/lib/apiTypes';

type Schemas = components['schemas'];

export const IMPORT_ID = '3f0c6d7e-1a2b-4c3d-8e9f-0a1b2c3d4e5f';
export const RUN_ID = '9b2e1f44-5c6d-4e7f-8a9b-0c1d2e3f4a5b';
export const FINDING_ID = 'c4d5e6f7-0a1b-4c2d-9e3f-4a5b6c7d8e9f';
export const RECORD_ID = 'e1f2a3b4-c5d6-4e7f-8091-a2b3c4d5e6f7';
export const COPY_ID = 'f2a3b4c5-d6e7-4f80-91a2-b3c4d5e6f7a8';
export const DOCUMENT_ID = '7c9e6679-7425-40de-944b-e07fc1f90ae7';

const HEADERS = ['Transaction Date', 'Narration', 'Reference', 'Counterparty', 'Amount (PKR)'];
const THRESHOLDS = { match_threshold: 0.85, probable_threshold: 0.6, amount_tolerance: 0.1 };

export function anImport(
  overrides: Partial<Schemas['ImportResponse']> = {},
): Schemas['ImportResponse'] {
  return {
    import_id: IMPORT_ID,
    source_filename: 'statement.csv',
    file_format: 'CSV',
    status: 'IMPORTED',
    headers: HEADERS,
    total_rows: 36,
    processed_rows: 36,
    accepted_count: 34,
    rejected_count: 2,
    batch_count: 1,
    mapping: null,
    mapping_source: 'SUGGESTED',
    rejected_rows: [
      { row_number: 4, reason: 'invalid_date', field: 'date' },
      { row_number: 9, reason: 'invalid_amount', field: 'amount' },
    ],
    has_rejected_rows_file: true,
    uploaded_at: '2026-10-14T09:00:00Z',
    completed_at: '2026-10-14T09:00:05Z',
    failure_reason: null,
    ...overrides,
  };
}

export function aPreview(
  overrides: Partial<Schemas['ImportPreviewResponse']> = {},
): Schemas['ImportPreviewResponse'] {
  return {
    transaction_import: anImport({ status: 'AWAITING_MAPPING', processed_rows: 0 }),
    rows: [['28/07/2025', 'SALARY CREDIT ZARNAB', 'SAL-2025-07', 'ZARNAB TEXTILE', '261,166.00']],
    proposal: {
      columns: {
        date: 'Transaction Date',
        description: 'Narration',
        reference: 'Reference',
        counterparty: 'Counterparty',
        amount: 'Amount (PKR)',
      },
      date_format: 'DD/MM/YYYY',
    },
    proposal_source: 'SUGGESTED',
    required_fields: ['date', 'description', 'amount'],
    ...overrides,
  };
}

export function aRun(overrides: Partial<Schemas['RunResponse']> = {}): Schemas['RunResponse'] {
  return {
    run_id: RUN_ID,
    status: 'COMPLETED',
    thresholds: THRESHOLDS,
    document_ids: [DOCUMENT_ID],
    import_ids: [IMPORT_ID],
    requested_at: '2026-10-14T09:10:00Z',
    started_at: '2026-10-14T09:10:01Z',
    completed_at: '2026-10-14T09:10:03Z',
    record_count: 36,
    entry_count: 12,
    matched_count: 11,
    aligned_count: 0,
    finding_count: 1,
    semantic_available: true,
    failure_reason: null,
    ...overrides,
  };
}

export function aFinding(
  overrides: Partial<Schemas['FindingResponse']> = {},
): Schemas['FindingResponse'] {
  return {
    finding_id: FINDING_ID,
    run_id: RUN_ID,
    finding_type: 'INCONSISTENT_AMOUNT',
    severity: 'MEDIUM',
    confidence: 0.89,
    explanation:
      'Potential discrepancy: the credit of Rs 251,166.00 on 28 Mar 2026 is Rs 10,000.00 less than the certified net pay. Requires review.',
    explained: true,
    period: '2026-03',
    comparison: [
      { field: 'amount', document_value: '261166.00', record_value: '251166.00', differs: true },
      { field: 'period', document_value: '2026-03', record_value: '2026-03-28', differs: false },
    ],
    record_ids: [RECORD_ID],
    match_method: 'FUZZY',
    match_score: 0.89,
    resolvable: true,
    resolution_status: 'OPEN',
    resolution_reason: null,
    decided_at: null,
    case_summary: null,
    ...overrides,
  };
}

export function aRecord(
  overrides: Partial<Schemas['RecordResponse']> = {},
): Schemas['RecordResponse'] {
  return {
    record_id: RECORD_ID,
    row_number: 29,
    record_date: '2026-03-28',
    amount: '251166.00',
    description: 'SALARY CREDIT ZARNAB TEXTILE MILLS PVT LTD 2026-03',
    counterparty: 'ZARNAB TEXTILE MILLS PVT LTD',
    reference: 'SAL-2026-03',
    ...overrides,
  };
}

export function aReport(
  overrides: Partial<Schemas['RunReportResponse']> = {},
): Schemas['RunReportResponse'] {
  return {
    run: aRun(),
    findings: [aFinding()],
    paired: [
      {
        document_id: DOCUMENT_ID,
        period: '2025-07',
        record_id: RECORD_ID,
        record: aRecord({ record_date: '2025-07-28', amount: '261166.00' }),
        match_method: 'FUZZY',
        score: 1,
        match_class: 'MATCHED',
      },
    ],
    all_matched: false,
    ...overrides,
  };
}

export function aFindingDetail(
  overrides: Partial<Schemas['FindingDetailResponse']> = {},
): Schemas['FindingDetailResponse'] {
  return {
    finding: aFinding(),
    records: [aRecord()],
    missing_record_ids: [],
    certificate: {
      document_id: DOCUMENT_ID,
      document_type: 'SALARY_CERTIFICATE',
      tax_year: 2026,
      party: 'Zarnab Textile Mills (Private) Limited',
    },
    thresholds: THRESHOLDS,
    ...overrides,
  };
}
