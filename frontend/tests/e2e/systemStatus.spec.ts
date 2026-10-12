import { expect, test } from '@playwright/test';

// M0 smoke path: browser -> Vite proxy -> FastAPI -> every store probe.
// It asserts the wiring, not store health: locally without Docker the stores
// are down and the page must still say so, rather than crash.
const STORE_NAMES = ['postgres', 'redis', 'qdrant', 'neo4j'];

test('home page shows the FinBot heading', async ({ page }) => {
  await page.goto('/');

  await expect(page.getByRole('heading', { name: 'FinBot' })).toBeVisible();
});

test('home page reports the status of every backing store', async ({ page }) => {
  await page.goto('/');

  const statusList = page.getByRole('region', { name: 'Service status' }).getByRole('listitem');
  await expect(statusList).toHaveCount(STORE_NAMES.length);
});

test('every API response carries a correlation id', async ({ page }) => {
  const responsePromise = page.waitForResponse((response) =>
    response.url().includes('/api/v1/health/ready'),
  );

  await page.goto('/');

  const response = await responsePromise;
  expect(response.headers()['x-correlation-id']).toBeTruthy();
});
