import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { sessionStore } from '../../../shared/session/sessionStore';
import { renderAtRoute } from '../../../test/renderWithProviders';
import { aSession } from '../../../test/sessionFixtures';
import { server } from '../../../test/setup';
import { LoginPage } from './LoginPage';

const SESSIONS_URL = '/api/v1/auth/sessions';
const destinations = [
  { path: '/profile', element: <p>profile page</p> },
  { path: '/documents', element: <p>documents page</p> },
];

async function signInThroughForm(state?: unknown) {
  const user = userEvent.setup();
  const rendered = renderAtRoute('/login', <LoginPage />, { routes: destinations });
  if (state !== undefined) {
    await rendered.router.navigate('/login', { state });
  }
  await user.type(screen.getByLabelText('Email'), 'areeb@example.com');
  await user.type(screen.getByLabelText('Password'), 'Tangerine-Falcon-42');
  await user.click(screen.getByRole('button', { name: 'Sign in' }));
  return rendered;
}

describe('LoginPage', () => {
  it('starts a session and opens the profile', async () => {
    server.use(http.post(SESSIONS_URL, () => HttpResponse.json(aSession(), { status: 201 })));

    await signInThroughForm();

    expect(await screen.findByText('profile page')).toBeInTheDocument();
    expect(sessionStore.getSnapshot().account?.email).toBe('areeb@example.com');
  });

  it('returns to the page that asked for sign-in', async () => {
    server.use(http.post(SESSIONS_URL, () => HttpResponse.json(aSession(), { status: 201 })));

    await signInThroughForm({ from: '/documents' });

    expect(await screen.findByText('documents page')).toBeInTheDocument();
  });

  it('ignores a return path that leaves the site', async () => {
    server.use(http.post(SESSIONS_URL, () => HttpResponse.json(aSession(), { status: 201 })));

    await signInThroughForm({ from: 'https://evil.example.com' });

    expect(await screen.findByText('profile page')).toBeInTheDocument();
  });

  it('shows one message for every credential failure', async () => {
    server.use(
      http.post(SESSIONS_URL, () =>
        HttpResponse.json({ status: 401, code: 'auth.invalid_credentials' }, { status: 401 }),
      ),
    );

    await signInThroughForm();

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'The email or password is incorrect.',
    );
  });

  it('asks for both fields before calling the server', async () => {
    const user = userEvent.setup();
    renderAtRoute('/login', <LoginPage />);

    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByText('Enter your email address.')).toBeInTheDocument();
    expect(screen.getByText('Enter your password.')).toBeInTheDocument();
  });
});
