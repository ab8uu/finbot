// The signed-in session, held in memory only. The access token is never put in
// localStorage or a readable cookie, so a script injected into the page cannot
// lift it from storage; a reload restores the session from the httpOnly
// refresh cookie instead (see sessionApi.restoreSession).
import type { components } from '../lib/apiTypes';

export type Account = components['schemas']['AccountResponse'];
export type SessionResponse = components['schemas']['SessionResponse'];

export interface SessionState {
  readonly accessToken: string | null;
  readonly account: Account | null;
}

type Listener = () => void;

const SIGNED_OUT: SessionState = { accessToken: null, account: null };

let state: SessionState = SIGNED_OUT;
const listeners = new Set<Listener>();

function publish(next: SessionState): void {
  state = next;
  listeners.forEach((listener) => {
    listener();
  });
}

export const sessionStore = {
  // Arrow functions, so React can be handed getSnapshot and subscribe directly.
  getSnapshot: (): SessionState => state,

  subscribe: (listener: Listener): (() => void) => {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  },

  /** Begin (or renew) a session from a sign-in, refresh or password change. */
  start: (session: SessionResponse): void => {
    publish({ accessToken: session.access_token, account: session.account });
  },

  /** Keep the session but show the account as the server now describes it. */
  updateAccount: (account: Account): void => {
    if (state.accessToken !== null) {
      publish({ ...state, account });
    }
  },

  clear: (): void => {
    if (state !== SIGNED_OUT) {
      publish(SIGNED_OUT);
    }
  },
};
