import { describe, expect, it } from 'vitest';

import { currentTaxYear, readIncome } from './income';

describe('readIncome', () => {
  it.each([
    ['Tax on a salary of 36 lakh for 2026', '3600000', false],
    ['I earn 1.5 lakh a month', '1800000', true],
    ['salary Rs 2,400,000', '2400000', false],
    ['150k per month', '1800000', true],
    ['1.2 crore income', '12000000', false],
    ['For 2026, tax on 2,400,000', '2400000', false],
    ['meri mahana tankhwah 90 hazar hai', '1080000', true],
  ])('reads %s', (text, yearly, monthly) => {
    expect(readIncome(text)).toEqual({ yearly, monthly });
  });

  it('finds nothing when no amount is given', () => {
    expect(readIncome('how much tax do I owe?')).toBeNull();
  });
});

describe('currentTaxYear', () => {
  it('names the year by the June it ends in', () => {
    expect(currentTaxYear(new Date('2026-11-12'))).toBe(2027);
    expect(currentTaxYear(new Date('2026-03-01'))).toBe(2026);
  });
});
