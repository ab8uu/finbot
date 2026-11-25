// Starting, renewing and ending sessions (UC-02). These calls use a bare HTTP
// client, not apiClient: apiClient retries through refreshSession, and the
// refresh call itself must never trigger another refresh.
import { createHttpClient, hasProblemCode, toApiError } from '../lib/http';
import { sessionStore, type Account, type SessionResponse } from './sessionStore';

const sessionHttp = createHttpClient();
const INVALID_TOKEN_CODE = 'auth.invalid_token';

let refreshInFlight: Promise<boolean> | null = null;

export interface Credentials {
  email: string;
  password: string;
  /** From the "I'm not a robot" box, when reCAPTCHA is on. */
  captcha_token?: string | null;
}

/** UC-02: sign in. The refresh token arrives as an httpOnly cookie the page never sees. */
export async function logIn(credentials: Credentials): Promise<Account> {
  try {
    const response = await sessionHttp.post<SessionResponse>('/auth/sessions', credentials);
    sessionStore.start(response.data);
    return response.data.account;
  } catch (error: unknown) {
    throw toApiError(error);
  }
}

/**
 * Exchange the refresh cookie for a new access token. Resolves ``false`` when
 * there is no valid session to renew.
 *
 * Concurrent callers share one request: the server rotates the cookie on every
 * refresh and treats a second use of the old one as theft, ending every session.
 */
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

/** UC-02: sign out. The local session ends even if the server cannot be reached. */
export async function logOut(): Promise<void> {
  try {
    await sessionHttp.delete('/auth/sessions/current');
  } finally {
    sessionStore.clear();
  }
}
