import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { server } from '../../test/setup';
import { aSession, signIn } from '../../test/sessionFixtures';
import { sessionStore } from '../session/sessionStore';
import { apiClient } from './apiClient';

const PROFILE_URL = '/api/v1/profile';
const TOKENS_URL = '/api/v1/auth/tokens';

function expiredToken() {
  return HttpResponse.json(
    { status: 401, code: 'auth.invalid_token', type: 'x', title: 'Unauthorized' },
    { status: 401 },
  );
}

describe('apiClient', () => {
  it('sends the access token of the current session', async () => {
    signIn(undefined, 'access-1');
    let seen: string | null = null;
    server.use(
      http.get(PROFILE_URL, ({ request }) => {
        seen = request.headers.get('authorization');
        return HttpResponse.json({});
      }),
    );

    await apiClient.get('/profile');

    expect(seen).toBe('Bearer access-1');
  });

  it('sends no Authorization header when signed out', async () => {
    let seen: string | null = 'unset';
    server.use(
      http.get(PROFILE_URL, ({ request }) => {
        seen = request.headers.get('authorization');
        return HttpResponse.json({});
      }),
    );

    await apiClient.get('/profile');

    expect(seen).toBeNull();
  });

  it('renews an expired session once and replays the request', async () => {
    signIn(undefined, 'expired');
    server.use(
      http.get(PROFILE_URL, ({ request }) =>
        request.headers.get('authorization') === 'Bearer fresh'
          ? HttpResponse.json({ ok: true })
          : expiredToken(),
      ),
      http.post(TOKENS_URL, () => HttpResponse.json(aSession('fresh'))),
    );

    const response = await apiClient.get<{ ok: boolean }>('/profile');

    expect(response.data.ok).toBe(true);
    expect(sessionStore.getSnapshot().accessToken).toBe('fresh');
  });

  it('shares one renewal between requests that expire together', async () => {
    signIn(undefined, 'expired');
    let renewals = 0;
    server.use(
      http.get(PROFILE_URL, ({ request }) =>
        request.headers.get('authorization') === 'Bearer fresh'
          ? HttpResponse.json({})
          : expiredToken(),
      ),
      http.post(TOKENS_URL, () => {
        renewals += 1;
        return HttpResponse.json(aSession('fresh'));
      }),
    );

    await Promise.all([apiClient.get('/profile'), apiClient.get('/profile')]);

    expect(renewals).toBe(1);
  });

  it('ends the session when it cannot be renewed', async () => {
    signIn(undefined, 'expired');
    server.use(http.get(PROFILE_URL, expiredToken), http.post(TOKENS_URL, expiredToken));

    await expect(apiClient.get('/profile')).rejects.toThrow();
    expect(sessionStore.getSnapshot().account).toBeNull();
  });

  it('does not try to renew a session that never started', async () => {
    let renewals = 0;
    server.use(
      http.get(PROFILE_URL, expiredToken),
      http.post(TOKENS_URL, () => {
        renewals += 1;
        return HttpResponse.json(aSession());
      }),
    );

    await expect(apiClient.get('/profile')).rejects.toThrow();
    expect(renewals).toBe(0);
  });
});
