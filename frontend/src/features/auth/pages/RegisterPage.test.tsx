import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { RegisterPage } from './RegisterPage';

const REGISTRATIONS_URL = '/api/v1/auth/registrations';
const STRONG_PASSWORD = 'Tangerine-Falcon-42';

async function fillIn(password = STRONG_PASSWORD, confirmation = password) {
  const user = userEvent.setup();
  renderAtRoute('/register', <RegisterPage />);
  await user.type(screen.getByLabelText('Full name'), 'Sana Mirza');
  await user.type(screen.getByLabelText('Email'), 'sana@example.com');
  await user.type(screen.getByLabelText('Password'), password);
  await user.type(screen.getByLabelText('Confirm password'), confirmation);
  return user;
}

// Typing whole forms keystroke by keystroke is slow when the suite runs in parallel.
describe('RegisterPage', { timeout: 20_000 }, () => {
  it('sends the registration and tells the user to check their email', async () => {
    let sent: unknown = null;
    server.use(
      http.post(REGISTRATIONS_URL, async ({ request }) => {
        sent = await request.json();
        return new HttpResponse(null, { status: 202 });
      }),
    );
    const user = await fillIn();

    await user.click(screen.getByLabelText('A tax professional'));
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(await screen.findByRole('status')).toHaveTextContent('sana@example.com');
    expect(sent).toEqual({
      full_name: 'Sana Mirza',
      email: 'sana@example.com',
      password: STRONG_PASSWORD,
      role: 'TAX_PROFESSIONAL',
    });
  });

  it('checks the passwords match before calling the server', async () => {
    const user = await fillIn(STRONG_PASSWORD, 'Something-Else-99');

    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(await screen.findByText('The passwords do not match.')).toBeInTheDocument();
  });

  it('flags a password that is too short', async () => {
    const user = await fillIn('short');

    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(await screen.findByText('Use at least 12 characters.')).toBeInTheDocument();
  });

  it('shows the server password policy reasons on the password field', async () => {
    server.use(
      http.post(REGISTRATIONS_URL, () =>
        HttpResponse.json(
          {
            status: 422,
            code: 'request.validation_failed',
            errors: [{ location: ['body', 'password'], message: 'x', type: 'too_common' }],
          },
          { status: 422 },
        ),
      ),
    );
    const user = await fillIn();

    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(await screen.findByText(/too common/)).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('explains a throttled attempt', async () => {
    server.use(
      http.post(REGISTRATIONS_URL, () =>
        HttpResponse.json({ status: 429, code: 'rate_limit.exceeded' }, { status: 429 }),
      ),
    );
    const user = await fillIn();

    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Too many attempts');
  });
});
