import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

import { signedInWithConsent } from './support/accounts';

// M6 accessibility: every main page, signed out and signed in, has no WCAG 2.1
// A or AA violation that axe-core can detect. Automated checks find only part
// of what a screen-reader user meets, so this is a floor, not a certificate.
const WCAG_AA = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'];

async function violations(page: Page, path: string): Promise<string[]> {
  // Entrance animations fade content in; measure contrast as it settles, not mid-fade.
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto(path);
  await page.getByRole('main').waitFor();
  const results = await new AxeBuilder({ page }).withTags(WCAG_AA).analyze();
  return results.violations.map(
    (violation) => `${path}: ${violation.id} (${String(violation.nodes.length)}) ${violation.help}`,
  );
}

test('the signed-out pages have no detectable WCAG 2.1 AA violations', async ({ page }) => {
  const found: string[] = [];
  for (const path of [
    '/',
    '/login',
    '/register',
    '/forgot-password',
    '/privacy',
    '/terms',
    '/status',
    '/no-such-page',
  ]) {
    found.push(...(await violations(page, path)));
  }

  expect(found).toEqual([]);
});

test('the signed-in pages have no detectable WCAG 2.1 AA violations', async ({ page, request }) => {
  await signedInWithConsent(page, request);
  const found: string[] = [];
  for (const path of [
    '/profile',
    '/documents',
    '/transactions',
    '/reconciliation',
    '/ask',
    '/calculate',
  ]) {
    found.push(...(await violations(page, path)));
  }

  expect(found).toEqual([]);
});
