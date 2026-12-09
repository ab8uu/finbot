import { createHttpClient, hasProblemCode, toApiError } from '../lib/http';
import { sessionStore, type Account, type SessionResponse } from './sessionStore';

const sessionHttp = createHttpClient();
const INVALID_TOKEN_CODE = 'auth.invalid_token';

let refreshInFlight: Promise<boolean> | null = null;

export interface Credentials {
  email: string;
  password: string;
  captcha_token?: string | null;
}

export async function logIn(credentials: Credentials): Promise<Account> {
  try {
    const response = await sessionHttp.post<SessionResponse>('/auth/sessions', credentials);
    sessionStore.start(response.data);
    return response.data.account;
  } catch (error: unknown) {
    throw toApiError(error);
  }
}

export function refreshSession(): Promise<boolean> {
  refreshInFlight ??= sessionHttp
    .post<SessionResponse>('/auth/tokens')
    .then(
      (response) => {
        sessionStore.start(response.data);
        return true;
      },
      (error: unknown) => {
        if (hasProblemCode(error, INVALID_TOKEN_CODE)) {
          sessionStore.clear();
          return false;
        }
        throw toApiError(error);
      },
    )
    .finally(() => {
      refreshInFlight = null;
    });
  return refreshInFlight;
}

export async function logOut(): Promise<void> {
  try {
    await sessionHttp.delete('/auth/sessions/current');
  } finally {
    sessionStore.clear();
  }
}
