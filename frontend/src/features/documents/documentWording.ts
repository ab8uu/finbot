// What the user reads for each field, state, rejection reason and validation code.
// The API sends stable codes only; every word shown lives here.
import type { DocumentStatus, RejectionReason } from './api/documentsApi';

export const STATUS_LABELS: Record<DocumentStatus, string> = {
  UPLOADED: 'Waiting to be read',
  MASKED: 'Reading',
  EXTRACTING: 'Extracting values',
  NEEDS_REVIEW: 'Needs your review',
  EXTRACTED: 'Confirmed',
  REJECTED: 'Could not be read',
  DISCARDED: 'Discarded',
};

export const REJECTION_MESSAGES: Record<RejectionReason, string> = {
  unreadable_file: 'The file could not be opened. Upload a PDF, JPEG or PNG.',
  image_quality_too_low:
    'The scan is too blurred, faint or small to read. Please upload a clearer copy.',
  unsupported_document_type:
    'This does not look like a salary certificate. FinBot reads salary certificates only for now.',
  ocr_failed: 'Reading the document failed three times. Please try uploading it again.',
  masking_failed:
    'Personal details could not be protected, so processing stopped. Please try again.',
  processing_failed: 'Something went wrong while reading the document. Please try again.',
};

const ISSUE_MESSAGES: Record<string, string> = {
  missing: 'Not found on the document. Please enter it.',
  invalid_amount: 'Enter an amount in rupees, for example 466,000.',
  invalid_date: 'Enter a date such as 15-07-2026.',
  invalid_tax_year: 'Enter a four-digit tax year.',
  invalid_cnic: 'A CNIC has 13 digits, for example 12345-1234567-1.',
  invalid_ntn: 'An NTN has 8 digits, for example 1234567-8.',
  invalid_iban: 'A Pakistani IBAN starts with PK and has 24 characters.',
  too_long: 'This is too long.',
  monthly_sum_mismatch: 'Does not equal the sum of the monthly figures.',
  net_mismatch: 'Gross salary minus tax does not equal net pay.',
  tax_year_mismatch: 'Differs from the tax year you selected.',
  date_before_tax_year: 'Falls before the tax year began.',
};

/** The message for a validation code from the server. */
export function describeIssue(code: string): string {
  return ISSUE_MESSAGES[code] ?? 'This value needs checking.';
}

const HEADER_FIELD_LABELS: Record<string, string> = {
  employer_name: 'Employer',
  employer_ntn: 'Employer NTN',
  employee_name: 'Employee name',
  employee_cnic: 'CNIC',
  employee_ntn: 'Employee NTN',
  designation: 'Designation',
  employee_number: 'Employee number',
  employee_iban: 'Salary account (IBAN)',
  tax_year: 'Tax year',
  total_gross_salary: 'Total gross salary',
  total_tax_deducted: 'Total tax deducted',
  total_net_paid: 'Total net paid',
  issue_date: 'Date of issue',
};

const COLUMN_LABELS: Record<string, string> = {
  gross_salary: 'gross salary',
  tax_deducted: 'tax deducted',
  net_paid: 'net paid',
};

const MONTHS = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

/** "monthly.2025-07.net_paid" -> { period: "2025-07", column: "net_paid" }. */
export function monthlyParts(fieldName: string): { period: string; column: string } | null {
  const match = /^monthly\.(\d{4}-\d{2})\.(\w+)$/.exec(fieldName);
  if (match === null) {
    return null;
  }
  const [, period = '', column = ''] = match;
  return { period, column };
}

/** "2025-07" -> "July 2025". */
export function periodLabel(period: string): string {
  const [year = '', month = ''] = period.split('-');
  return `${MONTHS[Number(month) - 1] ?? month} ${year}`;
}

/** A human name for any field of a salary certificate. */
export function fieldLabel(fieldName: string): string {
  const monthly = monthlyParts(fieldName);
  if (monthly !== null) {
    return `${periodLabel(monthly.period)}, ${COLUMN_LABELS[monthly.column] ?? monthly.column}`;
  }
  return HEADER_FIELD_LABELS[fieldName] ?? fieldName;
}
