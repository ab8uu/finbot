import { fireEvent, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it, vi } from 'vitest';

import type { Account } from '../../../shared/session/sessionStore';
import { sessionStore } from '../../../shared/session/sessionStore';
import { renderAtRoute } from '../../../test/renderWithProviders';
import { aSession, anAccount, signIn } from '../../../test/sessionFixtures';
import { server } from '../../../test/setup';
import { ProfilePage } from './ProfilePage';

const PROFILE_URL = '/api/v1/profile';
const ALL_CONSEQUENCES = [
  'new_uploads_and_imports_blocked',
  'queued_jobs_cancelled',
  'documents_discarded',
  'transaction_records_deleted',
  'finding_text_cleared',
  'tax_question_text_cleared',
  'audit_log_unchanged',
  'regrant_does_not_restore',
];

function serveProfile(account: Account) {
  server.use(http.get(PROFILE_URL, () => HttpResponse.json(account)));
}

function renderProfile(account: Account = anAccount(), tab?: string) {
  signIn(account);
  serveProfile(account);
  renderAtRoute('/profile', <ProfilePage />, {
    at: tab === undefined ? '/profile' : `/profile?tab=${tab}`,
  });
  return userEvent.setup();
}

/** A settings card, opening whichever tab holds it first. */
async function section(name: string) {
  await screen.findByRole('tablist', { name: 'Settings' });
  for (const tab of screen.getAllByRole('tab')) {
    if (screen.queryByRole('region', { name }) !== null) break;
    fireEvent.click(tab);
  }
  return within(await screen.findByRole('region', { name }));
}

describe('ProfilePage', () => {
  it('shows the current details', async () => {
    renderProfile();

    expect(await screen.findByLabelText('Full name')).toHaveValue('Areeb Khokhar');
    expect(screen.getByLabelText('Email')).toHaveValue('areeb@example.com');
  });

  it('reports a profile that cannot be loaded', async () => {
    signIn();
    server.use(
      http.get(PROFILE_URL, () =>
        HttpResponse.json({ status: 503, code: 'service.unavailable' }, { status: 503 }),
      ),
    );

    renderAtRoute('/profile', <ProfilePage />);

    expect(await screen.findByRole('alert')).toHaveTextContent('temporarily unavailable');
  });

  it('sends only the changed name', async () => {
    let sent: unknown = null;
    server.use(
      http.patch(PROFILE_URL, async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(anAccount({ full_name: 'Areeb K.' }));
      }),
    );
    const user = renderProfile();
    const details = await section('Your details');

    await user.clear(await details.findByLabelText('Full name'));
    await user.type(details.getByLabelText('Full name'), 'Areeb K.');
    await user.click(details.getByRole('button', { name: 'Save details' }));

    expect(await details.findByRole('status')).toHaveTextContent('saved');
    expect(sent).toEqual({ full_name: 'Areeb K.' });
    expect(sessionStore.getSnapshot().account?.full_name).toBe('Areeb K.');
  });

  it('asks for the current password before changing the email', async () => {
    const user = renderProfile();
    const details = await section('Your details');

    await user.clear(await details.findByLabelText('Email'));
    await user.type(details.getByLabelText('Email'), 'new@example.com');
    await user.click(details.getByRole('button', { name: 'Save details' }));

    expect(
      await details.findByText('Enter your current password to change your email address.'),
    ).toBeInTheDocument();
  });

  it('shows a refused current password on its field', async () => {
    server.use(
      http.patch(PROFILE_URL, () =>
        HttpResponse.json(
          {
            status: 422,
            code: 'request.validation_failed',
            errors: [{ location: ['body', 'current_password'], message: 'x', type: 'incorrect' }],
          },
          { status: 422 },
        ),
      ),
    );
    const user = renderProfile();
    const details = await section('Your details');

    await user.clear(await details.findByLabelText('Email'));
    await user.type(details.getByLabelText('Email'), 'new@example.com');
    await user.type(details.getByLabelText('Current password'), 'Not-My-Password-1');
    await user.click(details.getByRole('button', { name: 'Save details' }));

    expect(await details.findByText('The current password is incorrect.')).toBeInTheDocument();
  });

  it('changes the password and keeps this session on the new tokens', async () => {
    server.use(
      http.put(`${PROFILE_URL}/password`, () => HttpResponse.json(aSession('after-change'))),
    );
    const user = renderProfile();
    const password = await section('Password');

    await user.type(await password.findByLabelText('Current password'), 'Tangerine-Falcon-42');
    await user.type(password.getByLabelText('New password'), 'Copper-Lantern-77');
    await user.type(password.getByLabelText('Confirm new password'), 'Copper-Lantern-77');
    await user.click(password.getByRole('button', { name: 'Change password' }));

    expect(await password.findByRole('status')).toHaveTextContent('Other devices');
    expect(sessionStore.getSnapshot().accessToken).toBe('after-change');
  });

  it('offers a new confirmation link while the email is unconfirmed', async () => {
    let resent = false;
    server.use(
      http.post('/api/v1/auth/verification-emails', () => {
        resent = true;
        return new HttpResponse(null, { status: 202 });
      }),
    );
    const user = renderProfile(anAccount({ email_verified: false }));

    await user.click(await screen.findByRole('button', { name: 'Send a new confirmation link' }));

    expect(await (await section('Email confirmation')).findByRole('status')).toHaveTextContent(
      'on its way',
    );
    expect(resent).toBe(true);
  });

  it('does not offer consent until the email is confirmed', async () => {
    renderProfile(anAccount({ email_verified: false }), 'privacy');

    expect(await screen.findByRole('button', { name: 'Give consent' })).toBeDisabled();
  });

  it('records consent', async () => {
    server.use(
      http.post(`${PROFILE_URL}/consent-grants`, () =>
        HttpResponse.json(anAccount({ consent_granted_at: '2026-10-12T10:00:00Z' })),
      ),
    );
    const user = renderProfile(anAccount(), 'privacy');

    await user.click(await screen.findByRole('button', { name: 'Give consent' }));

    expect(await screen.findByText(/You gave consent on/)).toBeInTheDocument();
  });

  it('lists every consequence and withdraws only after confirmation', async () => {
    let sent: unknown = null;
    server.use(
      http.get(`${PROFILE_URL}/consent/withdrawal-impact`, () =>
        HttpResponse.json({ consequences: ALL_CONSEQUENCES, affected_records: { documents: 3 } }),
      ),
      http.post(`${PROFILE_URL}/consent-withdrawals`, async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(anAccount());
      }),
    );
    const user = renderProfile(
      anAccount({ consent_granted_at: '2026-10-12T10:00:00Z' }),
      'privacy',
    );

    await user.click(await screen.findByRole('button', { name: 'Withdraw consent…' }));
    const dialog = within(await screen.findByRole('dialog', { name: 'Withdraw consent?' }));
    expect(await dialog.findAllByRole('listitem')).toHaveLength(ALL_CONSEQUENCES.length + 1);
    expect(dialog.getByText(/does not bring back/)).toBeInTheDocument();
    expect(dialog.getByRole('button', { name: 'Withdraw consent' })).toBeDisabled();

    await user.click(dialog.getByRole('checkbox'));
    await user.click(dialog.getByRole('button', { name: 'Withdraw consent' }));

    expect(await screen.findByRole('button', { name: 'Give consent' })).toBeInTheDocument();
    expect(sent).toEqual({ consequences_confirmed: true });
  });

  it('keeps consent when the user backs out', async () => {
    server.use(
      http.get(`${PROFILE_URL}/consent/withdrawal-impact`, () =>
        HttpResponse.json({ consequences: ALL_CONSEQUENCES, affected_records: {} }),
      ),
    );
    const user = renderProfile(
      anAccount({ consent_granted_at: '2026-10-12T10:00:00Z' }),
      'privacy',
    );

    await user.click(await screen.findByRole('button', { name: 'Withdraw consent…' }));
    await user.click(await screen.findByRole('button', { name: 'Keep consent' }));

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(screen.getByText(/You gave consent on/)).toBeInTheDocument();
  });

  it('counts other sessions and signs them out', async () => {
    let active = 3;
    server.use(
      http.get(`${PROFILE_URL}/sessions`, () => HttpResponse.json({ active })),
      http.post(`${PROFILE_URL}/sessions/sign-out-others`, () => {
        active = 1;
        return HttpResponse.json(aSession('access-2'));
      }),
    );
    const user = renderProfile();
    const devices = await section('Signed-in devices');

    expect(await devices.findByText(/2 other sessions are signed in/)).toBeInTheDocument();
    await user.click(devices.getByRole('button', { name: 'Sign out of all other devices' }));

    expect(await devices.findByText('Only this browser is signed in.')).toBeInTheDocument();
    expect(sessionStore.getSnapshot().accessToken).toBe('access-2');
  });

  it('deletes the account only with the password and a confirmation', async () => {
    let body: unknown = null;
    server.use(
      http.post(`${PROFILE_URL}/closure`, async ({ request }) => {
        body = await request.json();
        return new HttpResponse(null, { status: 204 });
      }),
    );
    const user = renderProfile();
    const data = await section('Your data');

    await user.click(data.getByRole('button', { name: 'Delete my account' }));
    const confirm = data.getByRole('button', { name: 'Delete permanently' });
    expect(confirm).toBeDisabled();
    await user.type(data.getByLabelText('Your password'), 'Tangerine-Falcon-42');
    expect(confirm).toBeDisabled();
    await user.click(data.getByRole('checkbox'));
    await user.click(confirm);

    await vi.waitFor(() => {
      expect(body).toEqual({ current_password: 'Tangerine-Falcon-42', confirmed: true });
    });
    expect(sessionStore.getSnapshot().accessToken).toBeNull();
  });

  it('says when the password for deletion is wrong', async () => {
    server.use(
      http.post(`${PROFILE_URL}/closure`, () =>
        HttpResponse.json(
          {
            status: 422,
            code: 'request.invalid',
            errors: [
              { location: ['body', 'current_password'], message: 'incorrect', type: 'incorrect' },
            ],
          },
          { status: 422 },
        ),
      ),
    );
    const user = renderProfile();
    const data = await section('Your data');

    await user.click(data.getByRole('button', { name: 'Delete my account' }));
    await user.type(data.getByLabelText('Your password'), 'wrong-password');
    await user.click(data.getByRole('checkbox'));
    await user.click(data.getByRole('button', { name: 'Delete permanently' }));

    expect(await data.findByText('That password is not right.')).toBeInTheDocument();
  });

  it('does not offer deletion to an administrator', async () => {
    renderProfile(anAccount({ role: 'PLATFORM_ADMIN' }));
    const data = await section('Your data');

    expect(data.queryByRole('button', { name: 'Delete my account' })).not.toBeInTheDocument();
    expect(data.getByText(/removed by another administrator/)).toBeInTheDocument();
  });

  it('splits the settings into tabs and remembers the open one in the address', async () => {
    const user = renderProfile();

    const tabs = await screen.findAllByRole('tab');
    expect(tabs.map((tab) => tab.textContent)).toEqual([
      expect.stringContaining('Profile'),
      expect.stringContaining('Security'),
      expect.stringContaining('Privacy & data'),
    ]);
    expect(screen.getByLabelText('Full name')).toBeInTheDocument();

    await user.click(screen.getByRole('tab', { name: /Security/ }));

    expect(screen.getByRole('tab', { name: /Security/ })).toHaveAttribute('aria-selected', 'true');
    expect(screen.queryByLabelText('Full name')).not.toBeInTheDocument();
    expect(await screen.findByRole('region', { name: 'Signed-in devices' })).toBeInTheDocument();
  });
});
