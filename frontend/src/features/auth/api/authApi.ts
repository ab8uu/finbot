// UC-01 and UC-02 calls that do not start a session. Signing in and out live in
// shared/session because the HTTP client and route guards depend on them.
import { apiClient, toApiError } from '../../../shared/lib/apiClient';
import type { components } from '../../../shared/lib/apiTypes';

export type RegistrationRequest = components['schemas']['RegistrationRequest'];
export type PasswordResetConfirmation = components['schemas']['PasswordResetConfirmation'];

async function send(call: () => Promise<unknown>): Promise<void> {
  try {
    await call();
  } catch (error: unknown) {
    throw toApiError(error);
  }
}

/** UC-01: answers the same whether or not the email already has an account. */
export function register(request: RegistrationRequest): Promise<void> {
  return send(() => apiClient.post('/auth/registrations', request));
}

/** UC-01: confirm the address with the token from the emailed link. */
export function verifyEmail(token: string): Promise<void> {
  return send(() => apiClient.post('/auth/email-verifications', { token }));
}

/** UC-02 A1.2: answers the same whether or not the account exists. */
export function requestPasswordReset(email: string): Promise<void> {
  return send(() => apiClient.post('/auth/password-resets', { email }));
}

/** UC-02 A1.2: set a new password with the token from the emailed link. */
export function confirmPasswordReset(request: PasswordResetConfirmation): Promise<void> {
  return send(() => apiClient.post('/auth/password-resets/confirmation', request));
}
