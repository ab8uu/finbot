// Server-shaped account and session bodies for MSW handlers and session setup.
import type { Account, SessionResponse } from '../shared/session/sessionStore';
import { sessionStore } from '../shared/session/sessionStore';

export function anAccount(overrides: Partial<Account> = {}): Account {
  return {
    user_id: '0f8fad5b-d9cb-469f-a165-70867728950e',
    full_name: 'Areeb Khokhar',
    email: 'areeb@example.com',
    role: 'CITIZEN',
    email_verified: true,
    consent_granted_at: null,
    created_at: '2026-10-12T09:00:00Z',
    ...overrides,
  };
}

export function aSession(
  accessToken = 'access-1',
  account: Account = anAccount(),
): SessionResponse {
  return {
    access_token: accessToken,
    token_type: 'bearer',
    expires_at: '2026-10-12T09:15:00Z',
    account,
  };
}

/** Start a signed-in session without going through the sign-in page. */
export function signIn(account: Account = anAccount(), accessToken = 'access-1'): void {
  sessionStore.start(aSession(accessToken, account));
}
