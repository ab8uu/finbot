import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { server } from '../../test/setup';
import { aSession, anAccount, signIn } from '../../test/sessionFixtures';
import { ApiError } from '../lib/http';
import { logIn, logOut, refreshSession } from './sessionApi';
import { sessionStore } from './sessionStore';

const SESSIONS_URL = '/api/v1/auth/sessions';

describe('logIn', () => {
  it('starts a session with the returned token and account', async () => {
    server.use(http.post(SESSIONS_URL, () => HttpResponse.json(aSession('t1'), { status: 201 })));

    const account = await logIn({ email: 'areeb@example.com', password: 'secret' });

    expect(account.email).toBe('areeb@example.com');
    expect(sessionStore.getSnapshot().accessToken).toBe('t1');
  });

  it('rejects with the server code and leaves no session', async () => {
    server.use(
      http.post(SESSIONS_URL, () =>
        HttpResponse.json({ status: 401, code: 'auth.invalid_credentials' }, { status: 401 }),
      ),
    );

    const failure = logIn({ email: 'areeb@example.com', password: 'wrong' });

    await expect(failure).rejects.toBeInstanceOf(ApiError);
    await expect(failure).rejects.toMatchObject({ code: 'auth.invalid_credentials' });
    expect(sessionStore.getSnapshot().accessToken).toBeNull();
  });
});

describe('refreshSession', () => {
  it('resolves false and stays signed out when there is no valid cookie', async () => {
    server.use(
      http.post('/api/v1/auth/tokens', () =>
        HttpResponse.json({ status: 401, code: 'auth.invalid_token' }, { status: 401 }),
      ),
    );

    await expect(refreshSession()).resolves.toBe(false);
  });

  it('rejects when the server is unavailable rather than signing out silently', async () => {
    server.use(
      http.post('/api/v1/auth/tokens', () =>
        HttpResponse.json({ status: 503, code: 'service.unavailable' }, { status: 503 }),
      ),
    );

    await expect(refreshSession()).rejects.toMatchObject({ code: 'service.unavailable' });
  });
});

describe('logOut', () => {
  it('ends the local session even when the server cannot be reached', async () => {
    signIn(anAccount());
    server.use(http.delete(`${SESSIONS_URL}/current`, () => HttpResponse.error()));

    await expect(logOut()).rejects.toThrow();
    expect(sessionStore.getSnapshot().account).toBeNull();
  });
});

describe('sessionStore', () => {
  it('ignores account updates when nobody is signed in', () => {
    sessionStore.updateAccount(anAccount());

    expect(sessionStore.getSnapshot().account).toBeNull();
  });

  it('notifies subscribers until they unsubscribe', () => {
    let calls = 0;
    const unsubscribe = sessionStore.subscribe(() => {
      calls += 1;
    });

    signIn();
    unsubscribe();
    sessionStore.clear();

    expect(calls).toBe(1);
  });
});
