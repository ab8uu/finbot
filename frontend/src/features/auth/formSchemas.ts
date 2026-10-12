// Client-side checks give instant feedback only; the server re-checks every
// rule and its answer is final. Each schema's output is checked at compile time
// against the request type generated from the backend's OpenAPI schema.
import { z } from 'zod';

import type { components } from '../../shared/lib/apiTypes';
import { emailField, newPasswordField, PASSWORDS_DIFFER } from '../../shared/lib/fieldSchemas';

export { MIN_PASSWORD_LENGTH } from '../../shared/lib/fieldSchemas';

type Schemas = components['schemas'];

const MAX_FULL_NAME_LENGTH = 150;

export const registrationSchema = z
  .object({
    full_name: z
      .string()
      .trim()
      .min(1, 'Enter your full name.')
      .max(MAX_FULL_NAME_LENGTH, `Use at most ${String(MAX_FULL_NAME_LENGTH)} characters.`),
    email: emailField,
    password: newPasswordField,
    confirmPassword: z.string(),
    role: z.enum(['CITIZEN', 'TAX_PROFESSIONAL']),
  })
  .refine((values) => values.password === values.confirmPassword, PASSWORDS_DIFFER);

export const loginSchema = z.object({
  email: z.string().trim().min(1, 'Enter your email address.'),
  password: z.string().min(1, 'Enter your password.'),
}) satisfies z.ZodType<Schemas['LoginRequest']>;

export const resetRequestSchema = z.object({
  email: emailField,
}) satisfies z.ZodType<Schemas['PasswordResetRequest']>;

export const newPasswordSchema = z
  .object({ new_password: newPasswordField, confirmPassword: z.string() })
  .refine((values) => values.new_password === values.confirmPassword, PASSWORDS_DIFFER);

export type RegistrationValues = z.infer<typeof registrationSchema>;
export type LoginValues = z.infer<typeof loginSchema>;
export type ResetRequestValues = z.infer<typeof resetRequestSchema>;
export type NewPasswordValues = z.infer<typeof newPasswordSchema>;

/** The registration request, minus the confirmation field only the form needs. */
export function toRegistrationRequest(values: RegistrationValues): Schemas['RegistrationRequest'] {
  return {
    full_name: values.full_name,
    email: values.email,
    password: values.password,
    role: values.role,
  };
}
