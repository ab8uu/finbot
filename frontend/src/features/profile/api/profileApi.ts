// UC-03 calls. Every one acts on the signed-in user; there is no user id to send.
import { apiClient, toApiError } from '../../../shared/lib/apiClient';
import type { components } from '../../../shared/lib/apiTypes';
import { sessionStore, type Account } from '../../../shared/session/sessionStore';

type Schemas = components['schemas'];
export type ProfileUpdateRequest = Schemas['ProfileUpdateRequest'];
export type PasswordChangeRequest = Schemas['PasswordChangeRequest'];
export type WithdrawalImpact = Schemas['WithdrawalImpactResponse'];
export type WithdrawalConsequence = WithdrawalImpact['consequences'][number];

async function call<T>(request: () => Promise<{ data: T }>): Promise<T> {
  try {
    return (await request()).data;
  } catch (error: unknown) {
    throw toApiError(error);
  }
}

/** The account as the server describes it now; the session is kept in step. */
async function refreshedAccount(request: () => Promise<{ data: Account }>): Promise<Account> {
  const account = await call(request);
  sessionStore.updateAccount(account);
  return account;
}

export function fetchProfile(): Promise<Account> {
  return refreshedAccount(() => apiClient.get<Account>('/profile'));
}

/** UC-03 A3: change the name and/or email; a new email needs the current password. */
export function updateProfile(request: ProfileUpdateRequest): Promise<Account> {
  return refreshedAccount(() => apiClient.patch<Account>('/profile', request));
}

/** UC-03 A3.3: other sessions end; this one continues on the tokens returned. */
export async function changePassword(request: PasswordChangeRequest): Promise<void> {
  const session = await call(() =>
    apiClient.put<Schemas['SessionResponse']>('/profile/password', request),
  );
  sessionStore.start(session);
}

/** UC-02 A3.3: send a fresh confirmation link to the current address. */
export async function resendVerificationEmail(): Promise<void> {
  await call(() => apiClient.post('/auth/verification-emails'));
}

export function fetchWithdrawalImpact(): Promise<WithdrawalImpact> {
  return call(() => apiClient.get<WithdrawalImpact>('/profile/consent/withdrawal-impact'));
}

/** UC-03 A1.3: consent to processing of financial documents. */
export function grantConsent(): Promise<Account> {
  return refreshedAccount(() => apiClient.post<Account>('/profile/consent-grants'));
}

/** UC-03 A2.3: refused by the server unless the consequences were confirmed. */
export function withdrawConsent(consequencesConfirmed: boolean): Promise<Account> {
  return refreshedAccount(() =>
    apiClient.post<Account>('/profile/consent-withdrawals', {
      consequences_confirmed: consequencesConfirmed,
    }),
  );
}
