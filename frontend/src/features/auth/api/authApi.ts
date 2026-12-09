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

export function register(request: RegistrationRequest): Promise<void> {
  return send(() => apiClient.post('/auth/registrations', request));
}

export function verifyEmail(token: string): Promise<void> {
  return send(() => apiClient.post('/auth/email-verifications', { token }));
}

export function requestPasswordReset(email: string): Promise<void> {
  return send(() => apiClient.post('/auth/password-resets', { email }));
}

export function confirmPasswordReset(request: PasswordResetConfirmation): Promise<void> {
  return send(() => apiClient.post('/auth/password-resets/confirmation', request));
}
