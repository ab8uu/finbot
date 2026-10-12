// User-facing wording for the backend's stable error and reason codes. The
// server never sends prose to display, so every message lives here, once.
import { ApiError, type FieldProblem } from './http';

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
};

const MESSAGES_BY_REASON: Readonly<Record<string, string>> = {
  too_short: 'Use at least 12 characters.',
  too_long: 'Use at most 72 bytes; shorten the password.',
  too_common: 'This password is too common. Choose something less predictable.',
  contains_email: 'The password must not contain your email address.',
  single_repeated_character: 'The password must not repeat a single character.',
  incorrect: 'The current password is incorrect.',
  required: 'This field is required.',
  unavailable: 'This email address cannot be used.',
  value_error: 'Enter a valid value.',
  missing: 'This field is required.',
};

const FALLBACK_REASON = 'This value was not accepted.';

/** One sentence describing why a request failed, with a support reference when unexpected. */
export function describeError(error: unknown): string {
  const apiError = error instanceof ApiError ? error : null;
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
  return MESSAGES_BY_REASON[problem.reason] ?? FALLBACK_REASON;
}
