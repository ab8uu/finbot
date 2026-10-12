// Field rules shared by every form that takes an email or a new password. They
// mirror the backend's policy for instant feedback; the server's verdict is final.
import { z } from 'zod';

export const MIN_PASSWORD_LENGTH = 12;
const MAX_PASSWORD_BYTES = 72; // bcrypt reads no further
const utf8 = new TextEncoder();

export const newPasswordField = z
  .string()
  .min(MIN_PASSWORD_LENGTH, `Use at least ${String(MIN_PASSWORD_LENGTH)} characters.`)
  .refine((value) => utf8.encode(value).length <= MAX_PASSWORD_BYTES, {
    message: 'Use at most 72 bytes; shorten the password.',
  });

export const emailField = z.email('Enter a valid email address.');

/** Attach to a schema with ``confirmPassword`` so a mismatch shows on that field. */
export const PASSWORDS_DIFFER = {
  message: 'The passwords do not match.',
  path: ['confirmPassword'],
};
