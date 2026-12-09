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
  getSnapshot: (): SessionState => state,

  subscribe: (listener: Listener): (() => void) => {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  },

  start: (session: SessionResponse): void => {
    publish({ accessToken: session.access_token, account: session.account });
  },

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
