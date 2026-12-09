// User-facing wording for the backend's stable error and reason codes. The
// server never sends prose to display, so every message lives here, once.
import { ApiError, type FieldProblem } from './http';
import { NAME_DIGITS, NAME_SYMBOLS, NAME_TOO_SHORT } from './fieldSchemas';

const MESSAGES_BY_CODE: Readonly<Record<string, string>> = {
  // UC-02 E1.3: a wrong password, an unknown email and a locked account read the same.
  'auth.invalid_credentials': 'The email or password is incorrect.',
  'auth.invalid_link': 'This link is invalid, already used or expired. Please request a new one.',
  'auth.invalid_token': 'Your session has ended. Please sign in again.',
  'auth.email_not_verified': 'Please confirm your email address first.',
  'consent.confirmation_required': 'Please confirm that you understand what withdrawal does.',
  'rate_limit.exceeded': 'Too many attempts. Please wait a few minutes and try again.',
  'service.unavailable': 'FinBot is temporarily unavailable. Please try again shortly.',
  'network.unreachable': 'FinBot could not be reached. Check your connection and try again.',
  'request.validation_failed': 'Please correct the highlighted fields.',
  'consent.required': 'FinBot needs your consent before it can process your records.',
  'transactions.file_too_large': 'The file is larger than 20 MB.',
  'transactions.too_many_rows':
    'The file has more than 50,000 rows. Please split it and import each part.',
  'transactions.unreadable_file': 'The file cannot be read.',
  'transactions.invalid_state': 'This import has already moved on. Refresh to see where it is.',
  'transactions.import_not_found': 'This import does not exist or is no longer available.',
  'reconciliation.run_not_found': 'This reconciliation does not exist.',
  'finding.not_found': 'This finding does not exist.',
  'finding.invalid_state': 'A decision has already been recorded for this finding.',
  'tax_query.not_found': 'This question or conversation does not exist.',
  'tax_calculation.not_found': 'This calculation does not exist.',
};

const MESSAGES_BY_REASON: Readonly<Record<string, string>> = {
  captcha_failed: 'The “I’m not a robot” check did not pass. Tick the box again.',
  email_taken: 'An account already exists with this email. Sign in, or reset your password if you forgot it.',
  name_has_digits: NAME_DIGITS,
  name_has_symbols: NAME_SYMBOLS,
  name_too_few_letters: NAME_TOO_SHORT,
  too_short: 'Use at least 8 characters.',
  too_long: 'Use at most 72 bytes; shorten the password.',
  too_common: 'This password is too common. Please choose another.',
  contains_email: 'Please don\u2019t use your email in your password.',
  single_repeated_character: 'The password must not repeat a single character.',
  contains_name: 'Please don\u2019t use your name in your password.',
  too_weak: 'This password is too easy to guess. Make it longer, or mix in numbers and symbols.',
  breached: 'This password has leaked online before, so it is not safe. Please choose another.',
  incorrect: 'The current password is incorrect.',
  required: 'This field is required.',
  unavailable: 'This email address cannot be used.',
  value_error: 'Enter a valid value.',
  missing: 'This field is required.',
  unknown_column: "Choose one of the file's columns.",
  column_used_twice: 'Each column can be used for one field only.',
  unknown_document: 'Choose one of your certificates.',
  document_not_confirmed: "Confirm the certificate's fields before reconciling it.",
  document_not_reconcilable:
    'A bank statement is reconciled through its imported transactions. Import them from the statement first.',
  not_a_bank_statement: 'Only a confirmed bank statement can be imported as transactions.',
  unknown_import: 'Choose one of your imported record sets.',
  import_not_finished: 'Wait until the record set has finished importing.',
  probable_below_match_within_0_and_1:
    'The "probable" threshold must be below the "matched" threshold, both between 0 and 1.',
  out_of_range: 'Enter a value within the allowed range.',
  not_part_of_finding: 'That record is not part of this finding.',
  amount_required: 'Enter the corrected amount.',
  remove_a_copy: 'Choose the extra copy to remove.',
  record_no_longer_exists: 'That record no longer exists.',
};

const FALLBACK_REASON = 'This value was not accepted.';

// The same reason code means different things on different fields.
const MESSAGES_BY_FIELD_REASON: Readonly<Record<string, string>> = {
  'question.too_long': 'This question is too long. Ask it in under 1,000 characters.',
  'question.required': 'Type a question first.',
  'title.too_long': 'Use a shorter name for the chat.',
  'title.blank': 'Give the chat a name.',
  'tax_year.unsupported_tax_year': 'FinBot covers tax years 2023 to 2027. Choose one of those.',
  'taxable_income.too_long': 'That amount is too large.',
};

/** One sentence describing why a request failed, with a support reference when unexpected. */
/** A refusal the browser itself explains, before anything reaches the server. */
export class UserFacingError extends Error {
  override name = 'UserFacingError';
}

export function describeError(error: unknown, { inline = false } = {}): string {
  if (error instanceof UserFacingError) {
    return error.message;
  }
  const apiError = error instanceof ApiError ? error : null;
  // Where no form shows the field (the chat), say what was wrong with it.
  if (inline && apiError !== null && apiError.fieldProblems.length > 0) {
    return [...new Set(apiError.fieldProblems.map(describeFieldProblem))].join(' ');
  }
  const known = apiError !== null ? MESSAGES_BY_CODE[apiError.code] : undefined;
  if (known !== undefined) {
    return known;
  }
  const reference = apiError?.correlationId;
  return reference === undefined
    ? 'Something went wrong. Please try again.'
    : `Something went wrong. Please try again. (Reference: ${reference})`;
}

/** The message for one refused field. */
export function describeFieldProblem(problem: FieldProblem): string {
  return (
    MESSAGES_BY_FIELD_REASON[`${problem.field}.${problem.reason}`] ??
    MESSAGES_BY_REASON[problem.reason] ??
    FALLBACK_REASON
  );
}
