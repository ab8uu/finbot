// User-facing wording for imports, runs and findings. The server sends stable
// codes only; the sentences live here. Findings are always "potential" and
// "require review" (NFR-REL-06): FinBot never states a determination.
import type { DateFormat, ImportStatus, RecordField } from './api/importsApi';
import type {
  FindingType,
  MatchMethod,
  ResolutionStatus,
  RunStatus,
  Severity,
} from './api/reconciliationApi';

export const IMPORT_STATUS_TEXT: Record<ImportStatus, string> = {
  AWAITING_MAPPING: 'Waiting for you to confirm the columns',
  IMPORTING: 'Importing',
  IMPORTED: 'Imported',
  FAILED: 'Import failed',
  EXPIRED: 'Expired before the columns were confirmed',
  CANCELLED: 'Cancelled',
};

export const RECORD_FIELD_TEXT: Record<RecordField, string> = {
  date: 'Date',
  description: 'Description',
  amount: 'Amount',
  category: 'Category',
  counterparty: 'Counterparty',
  reference: 'Reference',
};

export const REQUIRED_FIELDS: readonly RecordField[] = ['date', 'description', 'amount'];
export const OPTIONAL_FIELDS: readonly RecordField[] = ['category', 'counterparty', 'reference'];
export const DATE_FORMATS: readonly DateFormat[] = [
  'DD/MM/YYYY',
  'MM/DD/YYYY',
  'YYYY-MM-DD',
  'DD-MMM-YYYY',
];

export const ROW_REASON_TEXT: Readonly<Record<string, string>> = {
  required: 'a required value is empty',
  invalid_date: 'the date cannot be read in the chosen format',
  date_out_of_range: 'the date is outside the supported years',
  invalid_amount: 'the amount is not a number',
  amount_out_of_range: 'the amount is too large',
  too_long: 'the text is too long',
};

export const FILE_REASON_TEXT: Readonly<Record<string, string>> = {
  cell_outside_columns: 'a row has more values than the header has columns',
  malformed_csv: 'the CSV is malformed (often an unclosed quote)',
  empty_header: 'a column has no header',
  duplicate_header: 'two columns have the same header',
  header_too_long: 'a column header is too long',
  no_header_row: 'the file is empty',
  no_data_rows: 'the file has a header but no rows',
  not_a_text_file: 'the file is not a CSV, XLSX or JSON file',
  malformed_json: 'the JSON is malformed',
  no_record_list: 'the JSON holds no single list of records',
  records_not_objects: 'the JSON list holds values that are not records',
  nested_value: 'a JSON record holds a nested object or list',
  unreadable_spreadsheet: 'the spreadsheet cannot be opened',
};

export const RUN_STATUS_TEXT: Record<RunStatus, string> = {
  QUEUED: 'Waiting to start',
  RUNNING: 'Comparing your records',
  COMPLETED: 'Report ready',
  FAILED: 'Could not be completed',
};

export const RUN_FAILURE_TEXT: Readonly<Record<string, string>> = {
  inputs_unavailable:
    'A certificate or record set in this run was discarded or withdrawn, so it could not run.',
  processing_failed: 'Something went wrong while comparing. Please try running it again.',
  'cancelled: consent withdrawn': 'Stopped because you withdrew consent.',
};

export const FINDING_TYPE_TEXT: Record<FindingType, string> = {
  MISSING: 'Missing credit',
  DUPLICATE: 'Duplicate record',
  INCONSISTENT_AMOUNT: 'Amount differs',
  TAX_FIELD_MISMATCH: 'Certificate figures disagree',
  UNUSUAL_PATTERN: 'Unusual pattern',
};

export const SEVERITY_TEXT: Record<Severity, string> = {
  HIGH: 'High',
  MEDIUM: 'Medium',
  LOW: 'Low',
};

export const METHOD_TEXT: Record<MatchMethod, string> = {
  EXACT: 'Exact match',
  FUZZY: 'Fuzzy name match',
  SEMANTIC: 'Semantic match',
};

export const RESOLUTION_TEXT: Record<ResolutionStatus, string> = {
  OPEN: 'Open',
  RESOLVED: 'Resolved',
  ACCEPTED: 'Accepted as expected',
  ESCALATED: 'Escalated',
};

export const COMPARISON_FIELD_TEXT: Readonly<Record<string, string>> = {
  amount: 'Amount',
  period: 'Month or payment',
  copies: 'Copies',
  gross_amount: 'Gross amount before tax',
  tax_deducted: 'Tax deducted',
  total_excl_tax: 'Value before sales tax',
  total_amount: 'Invoice total',
  tax_year: 'Tax year',
  payment_date: 'Date of payment',
  invoice_date: 'Invoice date',
  total_gross_salary: 'Total gross salary',
  total_tax_deducted: 'Total tax deducted',
  total_net_paid: 'Total net pay',
};

export { formatMoney } from '../../shared/lib/money';

const MONTH = new Intl.DateTimeFormat('en-GB', { month: 'long', year: 'numeric', timeZone: 'UTC' });
const DAY = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeZone: 'UTC' });

/** What kind of document a reconciled document is. */
export const DOCUMENT_KIND_TEXT: Readonly<Record<string, string>> = {
  SALARY_CERTIFICATE: 'Salary certificate',
  WITHHOLDING_CERTIFICATE: 'Withholding tax certificate',
  INVOICE: 'Invoice',
  BANK_STATEMENT: 'Bank statement',
};

/** Who the document says paid or was paid. */
export const PARTY_TEXT: Readonly<Record<string, string>> = {
  SALARY_CERTIFICATE: 'Employer',
  WITHHOLDING_CERTIFICATE: 'Withholding agent',
  INVOICE: 'Seller',
};

/**
 * An expected entry's label: ``2025-11`` as ``November 2025``, ``payment 2025-12-15``
 * as ``Payment of 15 Dec 2025``, ``invoice ROS-1`` as ``Invoice ROS-1``.
 */
export function formatPeriod(period: string): string {
  if (/^\d{4}-\d{2}$/.test(period)) {
    return MONTH.format(new Date(`${period}-01T00:00:00Z`));
  }
  const paidOn = /^payment (\d{4}-\d{2}-\d{2})$/.exec(period)?.[1];
  if (paidOn !== undefined) {
    return `Payment of ${DAY.format(new Date(`${paidOn}T00:00:00Z`))}`;
  }
  if (period.startsWith('invoice ')) {
    return `Invoice ${period.slice('invoice '.length)}`;
  }
  return period === 'payment' ? 'Payment in the tax year' : period;
}

/** An ISO date as ``28 Mar 2026``. */
export function formatDay(isoDate: string): string {
  return DAY.format(new Date(`${isoDate}T00:00:00Z`));
}

/** A score or confidence between 0 and 1 as a percentage. */
export function formatScore(score: number): string {
  return `${String(Math.round(score * 100))}%`;
}
