import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { ForgotPasswordPage } from './ForgotPasswordPage';
import { ResetPasswordPage } from './ResetPasswordPage';

const RESETS_URL = '/api/v1/auth/password-resets';
const NEW_PASSWORD = 'Copper-Lantern-77';

describe('ForgotPasswordPage', () => {
  it('confirms in words that are true whether or not the account exists', async () => {
    server.use(http.post(RESETS_URL, () => new HttpResponse(null, { status: 202 })));
    const user = userEvent.setup();
    renderAtRoute('/forgot-password', <ForgotPasswordPage />);

    await user.type(screen.getByLabelText('Email'), 'nobody@example.com');
    await user.click(screen.getByRole('button', { name: 'Send reset link' }));

    expect(await screen.findByRole('status')).toHaveTextContent('If an account uses that address');
  });

  it('rejects a malformed address before calling the server', async () => {
    const user = userEvent.setup();
    renderAtRoute('/forgot-password', <ForgotPasswordPage />);

    await user.type(screen.getByLabelText('Email'), 'not-an-email');
    await user.click(screen.getByRole('button', { name: 'Send reset link' }));

    expect(await screen.findByText('Enter a valid email address.')).toBeInTheDocument();
  });

  it('reports an unavailable service', async () => {
    server.use(
      http.post(RESETS_URL, () =>
        HttpResponse.json({ status: 503, code: 'service.unavailable' }, { status: 503 }),
      ),
    );
    const user = userEvent.setup();
    renderAtRoute('/forgot-password', <ForgotPasswordPage />);

    await user.type(screen.getByLabelText('Email'), 'areeb@example.com');
    await user.click(screen.getByRole('button', { name: 'Send reset link' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('temporarily unavailable');
  });
});

describe('ResetPasswordPage', () => {
  async function submitNewPassword(hash = '#token=reset-token') {
    const user = userEvent.setup();
    const rendered = renderAtRoute('/reset-password', <ResetPasswordPage />, {
      at: `/reset-password${hash}`,
    });
    await user.type(screen.getByLabelText('New password'), NEW_PASSWORD);
    await user.type(screen.getByLabelText('Confirm new password'), NEW_PASSWORD);
    await user.click(screen.getByRole('button', { name: 'Change password' }));
    return rendered;
  }

  it('sets the new password with the token from the link', async () => {
    let sent: unknown = null;
    server.use(
      http.post(`${RESETS_URL}/confirmation`, async ({ request }) => {
        sent = await request.json();
        return new HttpResponse(null, { status: 204 });
      }),
    );

    const { router } = await submitNewPassword();

    expect(await screen.findByRole('heading', { name: 'Password changed' })).toBeInTheDocument();
    expect(sent).toEqual({ token: 'reset-token', new_password: NEW_PASSWORD });
    expect(router.state.location.hash).toBe('');
  });

  it('offers a new link when this one no longer works', async () => {
    server.use(
      http.post(`${RESETS_URL}/confirmation`, () =>
        HttpResponse.json({ status: 422, code: 'auth.invalid_link' }, { status: 422 }),
      ),
    );

    await submitNewPassword();

    expect(await screen.findByRole('alert')).toHaveTextContent('expired');
    expect(screen.getByRole('link', { name: 'Request a new link' })).toBeInTheDocument();
  });

  it('shows the password policy reason on the field', async () => {
    server.use(
      http.post(`${RESETS_URL}/confirmation`, () =>
        HttpResponse.json(
          {
            status: 422,
            code: 'request.validation_failed',
            errors: [{ location: ['body', 'new_password'], message: 'x', type: 'contains_email' }],
          },
          { status: 422 },
        ),
      ),
    );

    await submitNewPassword();

    expect(await screen.findByText(/use your email in your password/)).toBeInTheDocument();
  });

  it('says so when the link has no token', () => {
    renderAtRoute('/reset-password', <ResetPasswordPage />);

    expect(screen.getByRole('alert')).toHaveTextContent('incomplete');
  });
});
