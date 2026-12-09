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
  yearly: string;
  monthly: boolean;
}

function scaled(number: string, unit: bigint): bigint {
  const [whole = '0', fraction = ''] = number.replaceAll(',', '').split('.');
  const digits = fraction.length;
  const scale = 10n ** BigInt(digits);
  return (BigInt(whole + fraction) * unit) / scale;
}

export function readIncome(text: string): Income | null {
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

export function currentTaxYear(today: Date = new Date()): number {
  return today.getMonth() >= 6 ? today.getFullYear() + 1 : today.getFullYear();
}
