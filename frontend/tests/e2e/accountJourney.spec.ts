import { expect, test } from '@playwright/test';

import { PASSWORD, register, signIn, tickRobotCheck, uniqueEmail } from './support/accounts';
import { waitForEmailLink } from './support/mailhog';

// UC-01 to UC-03 end to end: the real API, the real worker and real email (in
// MailHog).
const NEW_PASSWORD = 'Copper-Lantern-77';

test('register, confirm the email, sign in and give consent', async ({ page, request }) => {
  const email = uniqueEmail();
  await register(page, email);

  await page.goto(await waitForEmailLink(request, email, '/verify-email'));
  await expect(page.getByRole('heading', { name: 'Email confirmed' })).toBeVisible();
  expect(new URL(page.url()).hash).toBe('');

  await signIn(page, email, PASSWORD);
  await page.getByRole('tab', { name: /Privacy & data/ }).click();
  await page.getByRole('button', { name: 'Give consent' }).click();
  await expect(page.getByText(/You gave consent on/)).toBeVisible();

  // The session survives a reload through the httpOnly refresh cookie alone.
  await page.reload();
  await expect(page.getByText(/You gave consent on/)).toBeVisible();

  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible();
});

test('reset a forgotten password and sign in with the new one', async ({ page, request }) => {
  const email = uniqueEmail();
  await register(page, email);

  await page.goto('/forgot-password');
  await page.getByLabel('Email').fill(email);
  await page.getByRole('button', { name: 'Send reset link' }).click();
  await expect(page.getByRole('status')).toContainText('If an account uses that address');

  await page.goto(await waitForEmailLink(request, email, '/reset-password'));
  await page.getByLabel('New password', { exact: true }).fill(NEW_PASSWORD);
  await page.getByLabel('Confirm new password').fill(NEW_PASSWORD);
  await page.getByRole('button', { name: 'Change password' }).click();
  await expect(page.getByRole('heading', { name: 'Password changed' })).toBeVisible();

  await signIn(page, email, NEW_PASSWORD);
});

test('a wrong password is refused without saying why', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email').fill(uniqueEmail());
  await page.getByLabel('Password', { exact: true }).fill('Wrong-Password-123');
  await tickRobotCheck(page);
  await page.getByRole('button', { name: 'Sign in' }).click();

  await expect(page.getByRole('alert')).toHaveText('The email or password is incorrect.');
});
