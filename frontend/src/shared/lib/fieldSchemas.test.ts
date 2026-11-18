import { describe, expect, it } from 'vitest';

import { fullNameProblem, NAME_DIGITS, NAME_SYMBOLS, NAME_TOO_SHORT } from './fieldSchemas';

// The same cases as backend/tests/unit/domain/test_name_policy.py.
describe('fullNameProblem', () => {
  it.each([
    'Areeb Nawaz Khokhar',
    'عریب نواز کھوکھر',
    'مُحَمَّد علی',
    'José Müller',
    "Zoë O'Brien-Smith",
    'D’Souza',
    'Muhammad Ali Jr.',
    'Dr. Sana Iqbal',
    '  Areeb   Khokhar ',
  ])('accepts %s', (name) => {
    expect(fullNameProblem(name)).toBeNull();
  });

  it.each([
    ['Ali123', NAME_DIGITS],
    ['۱۲۳ علی', NAME_DIGITS],
    ['Ali@Khan', NAME_SYMBOLS],
    ['Ali_Khan', NAME_SYMBOLS],
    ['Ali 😀', NAME_SYMBOLS],
    ['Ali​Khan', NAME_SYMBOLS],
    ['-Ali', NAME_SYMBOLS],
    ['Ali--Khan', NAME_SYMBOLS],
    ['$$$', NAME_SYMBOLS],
    ['A', NAME_TOO_SHORT],
  ])('refuses %s', (name, message) => {
    expect(fullNameProblem(name)).toBe(message);
  });
});
