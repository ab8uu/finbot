import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
import { describe, expect, it } from 'vitest';

import { sessionStore } from '../shared/session/sessionStore';
import { aSession } from '../test/sessionFixtures';
import { server } from '../test/setup';
import { AppLayout } from './AppLayout';
import { ChatShell } from './ChatShell';
import { RequireSession } from './RequireSession';

const TOKENS_URL = '/api/v1/auth/tokens';

function noSession() {
  return HttpResponse.json({ status: 401, code: 'auth.invalid_token' }, { status: 401 });
}

function renderApp(at: string) {
  server.use(http.get('/api/v1/conversations', () => HttpResponse.json([])));
  const router = createMemoryRouter(
    [
      {
        element: <AppLayout />,
        children: [
          { path: '/', element: <p>home page</p> },
          { path: '/login', element: <p>login page</p> },
          { path: '/help', element: <p>help page</p> },
          {
            element: <RequireSession />,
            children: [
              {
                element: <ChatShell />,
                children: [{ path: '/profile', element: <p>profile page</p> }],
              },
            ],
          },
        ],
      },
    ],
    { initialEntries: [at] },
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

describe('AppLayout and RequireSession', () => {
  it('restores the session from the refresh cookie on load', async () => {
    server.use(http.post(TOKENS_URL, () => HttpResponse.json(aSession())));

    renderApp('/profile');

    expect(await screen.findByText('profile page')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Areeb Khokhar' })).toBeInTheDocument();
  });

  it('sends a signed-out visitor to sign in, remembering where they were going', async () => {
    server.use(http.post(TOKENS_URL, noSession));

    const router = renderApp('/profile');

    expect(await screen.findByText('login page')).toBeInTheDocument();
    expect(router.state.location.state).toEqual({ from: '/profile' });
  });

  it('offers sign-in and registration to visitors on public pages without their own frame', async () => {
    server.use(http.post(TOKENS_URL, noSession));

    renderApp('/help');

    expect(await screen.findByRole('link', { name: 'Create account' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Sign in' })).toBeInTheDocument();
  });

  it('signs out and returns to the sign-in page', async () => {
    server.use(
      http.post(TOKENS_URL, () => HttpResponse.json(aSession())),
      http.delete('/api/v1/auth/sessions/current', () => new HttpResponse(null, { status: 204 })),
    );
    const user = userEvent.setup();
    renderApp('/profile');

    await user.click(await screen.findByRole('button', { name: 'Sign out' }));

    expect(await screen.findByText('login page')).toBeInTheDocument();
    expect(sessionStore.getSnapshot().account).toBeNull();
  });
});
