import { readIncome } from './income';

export type ChatMode = 'ask' | 'calculate' | 'reconcile';

export interface Intent {
  mode: ChatMode;
  taxYear: number | null;
}

const FIRST_YEAR = 2023;
const LAST_YEAR = 2027;

const SPAN = /(?<!\d)(20\d{2})\s*[-/–]\s*(\d{2}|20\d{2})(?!\d)/;
const YEAR = /(?<!\d)(20\d{2})(?!\d)/;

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

export function withoutYears(text: string): string {
  return text.replace(SPAN, ' ');
}

export function detectIntent(text: string): Intent {
  const taxYear = yearIn(text);
  if (RECONCILE_WORD.test(text) || (COMPARE_WORD.test(text) && RECORDS.test(text))) {
    return { mode: 'reconcile', taxYear };
  }
  if (CALCULATE.test(text) && readIncome(withoutYears(text)) !== null) {
    return { mode: 'calculate', taxYear };
  }
  return { mode: 'ask', taxYear };
}
