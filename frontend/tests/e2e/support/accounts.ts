// Account steps shared by the end-to-end journeys: every journey registers its
// own unique address, so runs never collide.
import { expect, type APIRequestContext, type Page } from '@playwright/test';

import { waitForEmailLink } from './mailhog';

export const PASSWORD = 'Tangerine-Falcon-42';

/**
 * Tick reCAPTCHA's "I'm not a robot" box when the page shows one (local runs with
 * Google's always-pass test keys); CI builds without a site key show none.
 */
export async function tickRobotCheck(page: Page): Promise<void> {
  await page.waitForLoadState('networkidle');
  const frame = page.locator('iframe[title="reCAPTCHA"]');
  if ((await frame.count()) === 0) return;
  const box = page.frameLocator('iframe[title="reCAPTCHA"]').locator('#recaptcha-anchor');
  await box.click();
  await expect(box).toHaveAttribute('aria-checked', 'true');
}

export function uniqueEmail(): string {
  return `e2e-${String(Date.now())}-${String(Math.floor(Math.random() * 1e6))}@example.com`;
}

export async function register(page: Page, email: string): Promise<void> {
  await page.goto('/register');
  await page.getByLabel('Full name').fill('Journey Tester');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD);
  await page.getByLabel('Confirm password').fill(PASSWORD);
  await tickRobotCheck(page);
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page.getByRole('heading', { name: 'Check your email' })).toBeVisible();
}

export async function signIn(page: Page, email: string, password: string): Promise<void> {
  await page.goto('/login');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await tickRobotCheck(page);
  await page.getByRole('button', { name: 'Sign in' }).click();
  // Signing in opens the chat; these journeys continue from the profile.
  await expect(page).toHaveURL(/\/$/);
  await page.goto('/profile');
  await expect(page.getByRole('heading', { name: /Your profile/ })).toBeVisible();
}

/** A confirmed, signed-in account that has consented to document processing. */
export async function signedInWithConsent(page: Page, request: APIRequestContext): Promise<void> {
  const email = uniqueEmail();
  await register(page, email);
  await page.goto(await waitForEmailLink(request, email, '/verify-email'));
  await expect(page.getByRole('heading', { name: 'Email confirmed' })).toBeVisible();
  await signIn(page, email, PASSWORD);
  await page.getByRole('tab', { name: /Privacy & data/ }).click();
  await page.getByRole('button', { name: 'Give consent' }).click();
  await expect(page.getByText(/You gave consent on/)).toBeVisible();
}
