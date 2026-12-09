// What a chat message asks for, read from its words, so the chat needs no mode or
// tax-year picker. Fixed rules, like the server's question router: free, instant
// and testable. Anything that is not clearly a calculation or a reconciliation
// is asked as a tax question, which the server answers from the law (and which
// offers a calculation when the question asks for a figure).
import { readIncome } from './income';

export type ChatMode = 'ask' | 'calculate' | 'reconcile';

export interface Intent {
  mode: ChatMode;
  /** The tax year the message names, or null for the year in force. */
  taxYear: number | null;
}

// FinBot's law library covers these tax years.
const FIRST_YEAR = 2023;
const LAST_YEAR = 2027;

// "2025-26" or "2025/26" is the tax year ending in June 2026.
// No word boundary at the start, so "TY2026" counts.
const SPAN = /(?<!\d)(20\d{2})\s*[-/–]\s*(\d{2}|20\d{2})(?!\d)/;
const YEAR = /(?<!\d)(20\d{2})(?!\d)/;

// Reconciling is named outright, or is comparing the user's own records:
// "compare filer and non-filer rates" stays a question.
const RECONCILE_WORD = /\b(reconcil\w*|discrepanc\w*|mismatch\w*)\b/i;
const COMPARE_WORD = /\b(compar\w*|cross[- ]?check\w*|match\w*|tally)\b/i;
const RECORDS =
  /\b(bank|statements?|records?|transactions?|certificates?|invoices?|documents?|files?|uploads?)\b/i;
const CALCULATE =
  /\b(calculat\w*|comput\w*|work out|how much (income )?tax|tax (on|for)|my tax|tax payable|tax liability|kitna|kitni|kya tax)\b/i;

function yearIn(text: string): number | null {
  const span = SPAN.exec(text);
  const year = span?.[1] !== undefined ? Number(span[1]) + 1 : Number(YEAR.exec(text)?.[1] ?? NaN);
  return year >= FIRST_YEAR && year <= LAST_YEAR ? year : null;
}

/** The text with any "2025-26" span removed, so its "26" is not read as an income. */
export function withoutYears(text: string): string {
  return text.replace(SPAN, ' ');
}

/** Whether the message is a question, a calculation or a reconciliation, and its year. */
export function detectIntent(text: string): Intent {
  const taxYear = yearIn(text);
  if (RECONCILE_WORD.test(text) || (COMPARE_WORD.test(text) && RECORDS.test(text))) {
    return { mode: 'reconcile', taxYear };
  }
  // A calculation needs an amount; "how much tax is there on rent?" is a question.
  if (CALCULATE.test(text) && readIncome(withoutYears(text)) !== null) {
    return { mode: 'calculate', taxYear };
  }
  return { mode: 'ask', taxYear };
}
