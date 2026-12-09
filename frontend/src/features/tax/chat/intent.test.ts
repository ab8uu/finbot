import { describe, expect, it } from 'vitest';

import { detectIntent } from './intent';

describe('detectIntent', () => {
  it.each([
    ['What is the tax rate on bank profit for filers?', 'ask', null],
    ['How much tax is there on rental income?', 'ask', null],
    ['Compare filer and non-filer withholding rates', 'ask', null],
    ['Who deducts tax on my salary in tax year 2026?', 'ask', 2026],
    ['What changed for salaried people in 2024-25?', 'ask', 2025],
    ['Calculate tax on a salary of 36 lakh for 2026', 'calculate', 2026],
    ['how much tax on 1.5 lakh a month', 'calculate', null],
    ['tax on Rs 2,400,000 for TY2025', 'calculate', 2025],
    ['mera 50 hazar mahana salary pe kitna tax hai', 'calculate', null],
    ['Reconcile my records', 'reconcile', null],
    ['Compare my salary certificate with my bank statement', 'reconcile', null],
    ['Find discrepancies for 2025-26', 'reconcile', 2026],
    ['What is tax year 2019?', 'ask', null],
    // The demo script (demo/README.md).
    ['3 lakh mahana salary pe 2026 ka tax calculate karo', 'calculate', 2026],
    ['3600000 تنخواہ پر 2026 کا ٹیکس calculate کریں', 'calculate', 2026],
    ['Calculate tax on 36 lakh salary for 2027', 'calculate', 2027],
    ['Is the tax deducted on this certificate right for my salary in 2025-26?', 'ask', 2026],
    ['2025-26 ke liye mera salary certificate aur bank statement compare karo', 'reconcile', 2026],
    ['Reconcile my 2026 records', 'reconcile', 2026],
    ["Meri salary se tax kaun kaat'ta hai aur kab?", 'ask', null],
    ['Is there a surcharge on a salary above 1 crore in tax year 2027?', 'ask', 2027],
    ['Read this invoice for 2026 and tell me the totals', 'ask', 2026],
  ] as const)('%s', (text, mode, taxYear) => {
    expect(detectIntent(text)).toEqual({ mode, taxYear });
  });
});
