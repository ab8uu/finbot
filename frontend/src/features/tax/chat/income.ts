// Calculate mode reads the income from what was typed, the way people say it in
// Pakistan: "36 lakh", "1.5 crore", "150k a month", "Rs 2,400,000". Amounts
// stay strings of whole rupees, so none passes through a float's rounding.
const UNITS: Readonly<Record<string, bigint>> = {
  k: 1_000n,
  thousand: 1_000n,
  hazar: 1_000n,
  lakh: 100_000n,
  lac: 100_000n,
  lakhs: 100_000n,
  m: 1_000_000n,
  million: 1_000_000n,
  crore: 10_000_000n,
  cr: 10_000_000n,
};

const AMOUNT = /(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|hazar|lakhs?|lac|m|million|crore|cr)?\b/gi;
const YEAR = /^20\d\d$/;
const MONTHLY =
  /\b(a|per|every|each)\s+month\b|\bmonthly\b|\/\s*m(?:onth)?\b|\bmahana\b|\bmahina\b|ماہانہ/i;

export interface Income {
  /** Yearly income in whole rupees, as a decimal string. */
  yearly: string;
  monthly: boolean;
}

function scaled(number: string, unit: bigint): bigint {
  const [whole = '0', fraction = ''] = number.replaceAll(',', '').split('.');
  const digits = fraction.length;
  const scale = 10n ** BigInt(digits);
  return (BigInt(whole + fraction) * unit) / scale;
}

/** The income in a sentence, or null when there is none to read. */
export function readIncome(text: string): Income | null {
  // An amount with a unit wins; a bare 2026 is a tax year, not an income.
  const matches = [...text.matchAll(AMOUNT)].filter(
    (m) => m[2] !== undefined || !YEAR.test((m[1] ?? '').replace(/,+$/, '')),
  );
  const match = matches.find((m) => m[2] !== undefined) ?? matches[0];
  if (match?.[1] === undefined) return null;
  const unit = UNITS[(match[2] ?? '').toLowerCase()] ?? 1n;
  const amount = scaled(match[1], unit);
  if (amount <= 0n) return null;
  const monthly = MONTHLY.test(text);
  return { yearly: String(monthly ? amount * 12n : amount), monthly };
}

/** Pakistan's tax year runs July to June and is named for the June it ends in. */
export function currentTaxYear(today: Date = new Date()): number {
  return today.getMonth() >= 6 ? today.getFullYear() + 1 : today.getFullYear();
}
