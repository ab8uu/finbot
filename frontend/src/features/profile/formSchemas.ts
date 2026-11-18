// Client-side checks for the profile forms; the server re-checks every rule.
import { z } from 'zod';

import {
  emailField,
  fullNameField,
  newPasswordField,
  PASSWORDS_DIFFER,
} from '../../shared/lib/fieldSchemas';

export { MIN_PASSWORD_LENGTH } from '../../shared/lib/fieldSchemas';

/** UC-03 A3: changing the email additionally needs the current password. */
export function accountDetailsSchema(currentEmail: string) {
  return z
    .object({
      full_name: fullNameField,
      email: emailField,
      current_password: z.string(),
    })
    .refine(
      (values) =>
        values.email.trim().toLowerCase() === currentEmail || values.current_password !== '',
      {
        message: 'Enter your current password to change your email address.',
        path: ['current_password'],
      },
    );
}

export const passwordChangeSchema = z
  .object({
    current_password: z.string().min(1, 'Enter your current password.'),
    new_password: newPasswordField,
    confirmPassword: z.string(),
  })
  .refine((values) => values.new_password === values.confirmPassword, PASSWORDS_DIFFER);

export type AccountDetailsValues = z.infer<ReturnType<typeof accountDetailsSchema>>;
export type PasswordChangeValues = z.infer<typeof passwordChangeSchema>;
