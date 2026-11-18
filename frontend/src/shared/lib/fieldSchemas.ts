// Field rules shared by every form that takes an email or a new password. They
// mirror the backend's policy for instant feedback; the server's verdict is final.
import { z } from 'zod';

export const MIN_PASSWORD_LENGTH = 8;
const MAX_PASSWORD_BYTES = 72; // bcrypt reads no further
const utf8 = new TextEncoder();

export const newPasswordField = z
  .string()
  .min(MIN_PASSWORD_LENGTH, `Use at least ${String(MIN_PASSWORD_LENGTH)} characters.`)
  .refine((value) => utf8.encode(value).length <= MAX_PASSWORD_BYTES, {
    message: 'Use at most 72 bytes; shorten the password.',
  });

const MAX_FULL_NAME_LENGTH = 150;
export const NAME_DIGITS = 'A name can’t contain numbers.';
export const NAME_SYMBOLS =
  'Use letters only. Spaces, hyphens (-), apostrophes (’) and full stops are fine between them.';
export const NAME_TOO_SHORT = 'Enter your full name (at least two letters).';

/** The problem with a full name, as the server judges it (domain/name_policy.py). */
export function fullNameProblem(raw: string): string | null {
  const name = raw.normalize('NFC').split(/\s+/u).filter(Boolean).join(' ');
  if (/\p{N}/u.test(name)) return NAME_DIGITS;
  const stray = /[^\p{L}\p{M}\s\-'’.]/u.test(name);
  const badlyPlaced =
    (name !== '' && !/^\p{L}/u.test(name)) || /[-'’.]{2,}|[-'’] | [-'’.]/u.test(name);
  if (stray || badlyPlaced) return NAME_SYMBOLS;
  if ((name.match(/\p{L}/gu) ?? []).length < 2) return NAME_TOO_SHORT;
  return null;
}

export const fullNameField = z
  .string()
  .trim()
  .min(1, 'Enter your full name.')
  .max(MAX_FULL_NAME_LENGTH, `Use at most ${String(MAX_FULL_NAME_LENGTH)} characters.`)
  .superRefine((value, context) => {
    const problem = fullNameProblem(value);
    if (problem !== null) context.addIssue({ code: 'custom', message: problem });
  });

export const emailField = z.email('Enter a valid email address.');

/** Attach to a schema with ``confirmPassword`` so a mismatch shows on that field. */
export const PASSWORDS_DIFFER = {
  message: 'The passwords do not match.',
  path: ['confirmPassword'],
};
