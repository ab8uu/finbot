// A QA sweep of the whole UI: every page, on a phone and a desktop, signed out
// and signed in. Each page must load without a console error or a failed
// request, fit the screen without sideways scrolling, have one main heading,
// and give every button and field a name a screen reader can read. Unknown or
// mistyped addresses must land on a friendly page, never a blank one.
import { expect, test, type Page } from '@playwright/test';

import { signedInWithConsent } from './support/accounts';

const PUBLIC_PAGES = [
  '/',
  '/login',
  '/register',
  '/forgot-password',
  '/privacy',
  '/terms',
  '/status',
];
const MEMBER_PAGES = [
  '/',
  '/profile',
  '/documents',
  '/transactions',
  '/reconciliation',
  '/ask',
  '/calculate',
];
const BROKEN_ADDRESSES = [
  '/no-such-page',
  '/c/not-a-uuid',
  '/c/00000000-0000-4000-8000-000000000000',
  '/documents/not-a-uuid',
  '/documents/00000000-0000-4000-8000-000000000000',
  '/calculations/00000000-0000-4000-8000-000000000000',
  '/findings/%2e%2e',
  '/reset-password',
  '/verify-email',
];
const VIEWPORTS = [
  { name: 'phone', width: 375, height: 740 },
  { name: 'desktop', width: 1366, height: 860 },
];

function watch(page: Page): string[] {
  const problems: string[] = [];
  page.on('console', (message) => {
    // A refused request (401/404) is logged by the browser; that is not a page error.
    // Only FinBot's own errors count, not those of Google's reCAPTCHA frame.
    const ours = message.location().url.startsWith(new URL(page.url()).origin);
    if (message.type() === 'error' && ours && !/Failed to load resource/.test(message.text())) {
      problems.push(`console: ${message.text()}`);
    }
  });
  page.on('pageerror', (error) => problems.push(`crash: ${error.message}`));
  page.on('response', (response) => {
    if (response.status() >= 500) problems.push(`${String(response.status())} ${response.url()}`);
  });
  return problems;
}

async function checkPage(page: Page, address: string): Promise<void> {
  await page.goto(address);
  await page.waitForLoadState('networkidle');
  const sideways = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(sideways, `${address} scrolls sideways`).toBeLessThanOrEqual(1);
  await expect(page.locator('h1').first(), `${address} has no main heading`).toBeVisible();
  const unnamed = await page.evaluate(() =>
    [...document.querySelectorAll('button, input:not([type=hidden]), select, textarea, a[href]')]
      .filter((element) => {
        const box = (element as HTMLElement).getBoundingClientRect();
        if (box.width === 0 || box.height === 0) return false;
        const named =
          element.getAttribute('aria-label') ??
          element.getAttribute('aria-labelledby') ??
          element.getAttribute('title') ??
          ((element as HTMLInputElement).labels?.length ? 'label' : null) ??
          element.getAttribute('placeholder');
        return !named && element.textContent.trim() === '';
      })
      .map((element) => element.outerHTML.slice(0, 120)),
  );
  expect(unnamed, `${address} has controls without a name`).toEqual([]);
}

for (const viewport of VIEWPORTS) {
  test.describe(`on a ${viewport.name}`, () => {
    test.use({ viewport: { width: viewport.width, height: viewport.height } });

    test('every public page loads cleanly and fits', async ({ page }) => {
      const problems = watch(page);
      for (const address of PUBLIC_PAGES) await checkPage(page, address);
      expect(problems).toEqual([]);
    });

    test('broken and private addresses land on a friendly page', async ({ page }) => {
      const problems = watch(page);
      for (const address of BROKEN_ADDRESSES) {
        await page.goto(address);
        await page.waitForLoadState('networkidle');
        await expect(page.locator('h1').first(), address).toBeVisible();
      }
      // Signed out, a member page asks you to sign in.
      await page.goto('/profile');
      await expect(page).toHaveURL(/\/login/);
      expect(problems).toEqual([]);
    });

    test('every member page loads cleanly and fits', async ({ page, request }) => {
      test.setTimeout(120_000);
      await signedInWithConsent(page, request);
      const problems = watch(page);
      for (const address of MEMBER_PAGES) await checkPage(page, address);
      for (const address of BROKEN_ADDRESSES.slice(0, 7)) {
        await page.goto(address);
        await page.waitForLoadState('networkidle');
        await expect(page.locator('body')).not.toHaveText(/^\s*$/);
      }
      expect(problems).toEqual([]);
    });
  });
}
