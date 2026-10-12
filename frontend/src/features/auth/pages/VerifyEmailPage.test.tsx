import { screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { StrictMode } from 'react';
import { describe, expect, it } from 'vitest';

import { renderAtRoute } from '../../../test/renderWithProviders';
import { signIn } from '../../../test/sessionFixtures';
import { server } from '../../../test/setup';
import { VerifyEmailPage } from './VerifyEmailPage';

const VERIFICATIONS_URL = '/api/v1/auth/email-verifications';

function renderWithToken(hash = '#token=link-token') {
  return renderAtRoute(
    '/verify-email',
    <StrictMode>
      <VerifyEmailPage />
    </StrictMode>,
    { at: `/verify-email${hash}` },
  );
}

describe('VerifyEmailPage', () => {
  it('confirms the address with the token from the link, exactly once', async () => {
    const received: unknown[] = [];
    server.use(
      http.post(VERIFICATIONS_URL, async ({ request }) => {
        received.push(await request.json());
        return new HttpResponse(null, { status: 204 });
      }),
    );

    renderWithToken();

    expect(await screen.findByRole('heading', { name: 'Email confirmed' })).toBeInTheDocument();
    expect(received).toEqual([{ token: 'link-token' }]);
  });

  it('removes the token from the address bar', async () => {
    server.use(http.post(VERIFICATIONS_URL, () => new HttpResponse(null, { status: 204 })));

    const { router } = renderWithToken();

    await screen.findByRole('heading', { name: 'Email confirmed' });
    expect(router.state.location.hash).toBe('');
  });

  it('explains an expired or used link and how to get a new one', async () => {
    server.use(
      http.post(VERIFICATIONS_URL, () =>
        HttpResponse.json({ status: 422, code: 'auth.invalid_link' }, { status: 422 }),
      ),
    );

    renderWithToken();

    expect(await screen.findByRole('alert')).toHaveTextContent('invalid, already used or expired');
    expect(screen.getByText('Sign in to send yourself a new confirmation link.')).toBeVisible();
  });

  it('points a signed-in user to their profile for a new link', async () => {
    signIn();
    server.use(
      http.post(VERIFICATIONS_URL, () =>
        HttpResponse.json({ status: 422, code: 'auth.invalid_link' }, { status: 422 }),
      ),
    );

    renderWithToken();

    expect(await screen.findByRole('link', { name: 'Go to your profile' })).toBeInTheDocument();
  });

  it('says so when the link has no token', () => {
    renderWithToken('');

    expect(screen.getByRole('alert')).toHaveTextContent('incomplete');
  });
});
