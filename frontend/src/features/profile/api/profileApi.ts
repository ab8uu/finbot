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

async function refreshedAccount(request: () => Promise<{ data: Account }>): Promise<Account> {
  const account = await call(request);
  sessionStore.updateAccount(account);
  return account;
}

export function fetchProfile(): Promise<Account> {
  return refreshedAccount(() => apiClient.get<Account>('/profile'));
}

export function updateProfile(request: ProfileUpdateRequest): Promise<Account> {
  return refreshedAccount(() => apiClient.patch<Account>('/profile', request));
}

export async function changePassword(request: PasswordChangeRequest): Promise<void> {
  const session = await call(() =>
    apiClient.put<Schemas['SessionResponse']>('/profile/password', request),
  );
  sessionStore.start(session);
}

export async function resendVerificationEmail(): Promise<void> {
  await call(() => apiClient.post('/auth/verification-emails'));
}

export function fetchWithdrawalImpact(): Promise<WithdrawalImpact> {
  return call(() => apiClient.get<WithdrawalImpact>('/profile/consent/withdrawal-impact'));
}

export function grantConsent(): Promise<Account> {
  return refreshedAccount(() => apiClient.post<Account>('/profile/consent-grants'));
}

export function withdrawConsent(consequencesConfirmed: boolean): Promise<Account> {
  return refreshedAccount(() =>
    apiClient.post<Account>('/profile/consent-withdrawals', {
      consequences_confirmed: consequencesConfirmed,
    }),
  );
}

export async function fetchActiveSessions(): Promise<number> {
  const body = await call(() =>
    apiClient.get<Schemas['ActiveSessionsResponse']>('/profile/sessions'),
  );
  return body.active;
}

export async function signOutOtherDevices(): Promise<void> {
  const session = await call(() =>
    apiClient.post<Schemas['SessionResponse']>('/profile/sessions/sign-out-others'),
  );
  sessionStore.start(session);
}

export async function downloadMyData(): Promise<void> {
  const blob = await call(() => apiClient.get<Blob>('/profile/export', { responseType: 'blob' }));
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `finbot-data-${new Date().toISOString().slice(0, 10)}.json`;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export async function deleteAccount(currentPassword: string): Promise<void> {
  await call(() =>
    apiClient.post('/profile/closure', { current_password: currentPassword, confirmed: true }),
  );
  sessionStore.clear();
}
