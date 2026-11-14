// User-facing wording for tax questions and calculations. The server sends stable
// codes only; the sentences live here. FinBot gives decision support, never a
// determination, and never shows a generated answer it could not verify.
import type {
  CalculationOutcome,
  EffectiveDateSource,
  QueryOutcome,
  RetrievalMode,
  RunStatus,
} from './api/taxApi';

export const WORKING_TEXT: Record<RunStatus, string> = {
  QUEUED: 'Waiting to start',
  RUNNING: 'Reading the law and checking every claim',
  COMPLETED: 'Done',
  FAILED: 'Could not be completed',
};

export const OUTCOME_TEXT: Record<QueryOutcome, string> = {
  ANSWERED: 'Verified answer',
  DEGRADED_RETRIEVAL: 'Verified answer, from a partial search',
  EVIDENCE_ONLY: 'The law FinBot found, without an explanation',
  ESCALATED_UNSUPPORTED: 'FinBot could not verify an answer',
  OUT_OF_SCOPE: 'Outside what FinBot can answer',
  GENERAL_REPLY: 'General reply - not tax advice, and not checked against the law',
};

/** UC-12 A1.1: why the law was read as at this date. */
export const DATE_SOURCE_TEXT: Record<EffectiveDateSource, string> = {
  TRANSACTION_DATE: 'the date of the record the question is about',
  SELECTED_TAX_YEAR: 'the last day of the tax year you chose',
  DOCUMENT_TAX_YEAR: 'the last day of the tax year of your document',
  CURRENT_TAX_YEAR: 'the last day of the current tax year',
};

/** UC-12 E2.3 and E3.4: an answer from a partial search says so. */
export const DEGRADED_TEXT: Partial<Record<RetrievalMode, string>> = {
  DEGRADED_NO_VECTOR:
    'Part of FinBot’s search was unavailable, so it looked the law up by topic only. The answer was still verified, but it may have missed a relevant provision.',
  DEGRADED_NO_GRAPH:
    'Part of FinBot’s search was unavailable, so cross-references between provisions were not followed. The answer was still verified, but it may have missed a related provision.',
};

export const QUESTION_EXPLAINED: Partial<Record<QueryOutcome, string>> = {
  EVIDENCE_ONLY:
    'FinBot could not prepare an explanation right now. These are the provisions it found; read them, or ask again later.',
  ESCALATED_UNSUPPORTED:
    'FinBot drafted an answer but could not verify every part of it against the law, so it is not shown. These are the provisions it found.',
  OUT_OF_SCOPE:
    'FinBot holds no provision that answers this question. It covers income tax on salary under the Income Tax Ordinance, 2001, for tax years 2023 to 2027.',
};

/** The case summary's reason codes. */
export const CASE_REASON_TEXT: Readonly<Record<string, string>> = {
  no_relevant_evidence: 'No relevant provision was found.',
  claims_not_supported: 'Not every claim could be verified against the law.',
  date_outside_coverage: 'FinBot does not hold the law for that tax year.',
  no_active_knowledge_base: 'FinBot’s copy of the law is not available right now.',
  no_supported_rule: 'FinBot has no tested rule for that tax year.',
  rule_blocked:
    'The rule for that tax year failed its own checks and has been blocked until it is fixed.',
  unsupported_scenario:
    'FinBot calculates tax only for salaried individuals, whose salary is more than 75% of taxable income.',
  provisions_not_confirmed:
    'FinBot could not confirm the provisions the rule applies were in force on that date.',
  invalid_inputs: 'The inputs could not be read.',
};

export const ESCALATION_TEXT =
  'A case summary has been saved so a tax professional can pick this up. Referral to a professional is not available in this version of FinBot.';

export const FAILURE_TEXT: Readonly<Record<string, string>> = {
  masking_failed:
    'FinBot could not safely remove personal details from your question, so it did not process it. Try rephrasing it without personal details.',
  retrieval_unavailable: 'FinBot’s copy of the law could not be searched. Please try again later.',
  processing_failed: 'Something went wrong. Please try again.',
};

export const CALCULATION_OUTCOME_TEXT: Record<CalculationOutcome, string> = {
  CALCULATED: 'Calculated and explained',
  UNEXPLAINED: 'Calculated',
  DECLINED: 'Not calculated',
};

export const UNEXPLAINED_TEXT =
  'This figure comes from FinBot’s tested rule. An explanation could not be verified, so none is shown.';

export const FIELD_REASON_TEXT: Readonly<Record<string, string>> = {
  negative: 'Enter an amount of zero or more.',
  too_many_decimals: 'Use at most two decimal places.',
  too_large: 'This amount is too large to be a real income.',
  not_a_number: 'Enter an amount in rupees, for example 3600000.',
  unsupported_tax_year: 'Choose a tax year from 2003 on.',
  unknown_conversation: 'This conversation is no longer available. Start a new question.',
};

export function percent(confidence: number): string {
  return `${String(Math.round(confidence * 100))}%`;
}
