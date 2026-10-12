import { expect, test, type Page } from '@playwright/test';

import { waitForEmailLink } from './support/mailhog';

// UC-01 to UC-03 end to end: the real API, the real worker and real email (in
// MailHog). Each test registers its own unique address, so runs never collide.
const PASSWORD = 'Tangerine-Falcon-42';
const NEW_PASSWORD = 'Copper-Lantern-77';

function uniqueEmail(): string {
  return `e2e-${String(Date.now())}-${String(Math.floor(Math.random() * 1e6))}@example.com`;
}

async function register(page: Page, email: string): Promise<void> {
  await page.goto('/register');
  await page.getByLabel('Full name').fill('Journey Tester');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD);
  await page.getByLabel('Confirm password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page.getByRole('heading', { name: 'Check your email' })).toBeVisible();
}

async function signIn(page: Page, email: string, password: string): Promise<void> {
  await page.goto('/login');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('heading', { name: 'Your profile' })).toBeVisible();
}

test('register, confirm the email, sign in and give consent', async ({ page, request }) => {
  const email = uniqueEmail();
  await register(page, email);

  await page.goto(await waitForEmailLink(request, email, '/verify-email'));
  await expect(page.getByRole('heading', { name: 'Email confirmed' })).toBeVisible();
  expect(new URL(page.url()).hash).toBe('');

  await signIn(page, email, PASSWORD);
  await page.getByRole('button', { name: 'Give consent' }).click();
  await expect(page.getByText(/You gave consent on/)).toBeVisible();

  // The session survives a reload through the httpOnly refresh cookie alone.
  await page.reload();
  await expect(page.getByText(/You gave consent on/)).toBeVisible();

  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page.getByRole('heading', { name: 'Sign in to FinBot' })).toBeVisible();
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
  await page.getByRole('button', { name: 'Sign in' }).click();

  await expect(page.getByRole('alert')).toHaveText('The email or password is incorrect.');
});
