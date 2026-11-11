import { describe, expect, it } from 'vitest';

import { formatDay, formatMoney, formatPeriod, formatScore } from './reconciliationWording';

describe('formatMoney', () => {
  it.each([
    ['261166.00', 'Rs 261,166.00'],
    ['-14250.5', 'Rs -14,250.50'],
    ['0', 'Rs 0.00'],
    ['9999999999999999.99', 'Rs 9,999,999,999,999,999.99'],
  ])('writes %s as %s, without a float', (amount, expected) => {
    expect(formatMoney(amount)).toBe(expected);
  });
});

describe('dates and scores', () => {
  it('writes a month in full', () => {
    expect(formatPeriod('2025-11')).toBe('November 2025');
  });

  it('names a withholding payment and an invoice', () => {
    expect(formatPeriod('payment 2025-12-15')).toBe('Payment of 15 Dec 2025');
    expect(formatPeriod('payment')).toBe('Payment in the tax year');
    expect(formatPeriod('invoice ROS-2026-0193')).toBe('Invoice ROS-2026-0193');
  });

  it('writes a day in the medium style', () => {
    expect(formatDay('2026-03-28')).toBe('28 Mar 2026');
  });

  it('writes a score as a percentage', () => {
    expect(formatScore(0.8928)).toBe('89%');
  });
});
