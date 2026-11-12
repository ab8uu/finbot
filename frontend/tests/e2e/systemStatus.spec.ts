import { expect, test } from '@playwright/test';

// M0 smoke path: browser -> Vite proxy -> FastAPI -> every store probe.
// It asserts the wiring, not store health: locally without Docker the stores
// are down and the page must still say so, rather than crash.
const STORE_NAMES = ['postgres', 'redis', 'qdrant', 'neo4j'];

test('the landing page introduces FinBot', async ({ page }) => {
  await page.goto('/');

  await expect(page.getByRole('heading', { level: 1 })).toContainText('Understand your taxes');
});

test('the status page reports every backing store', async ({ page }) => {
  await page.goto('/status');

  const statusList = page.getByRole('region', { name: 'Service status' }).getByRole('listitem');
  await expect(statusList).toHaveCount(STORE_NAMES.length);
});

test('every API response carries a correlation id', async ({ page }) => {
  const responsePromise = page.waitForResponse((response) =>
    response.url().includes('/api/v1/health/ready'),
  );

  await page.goto('/status');

  const response = await responsePromise;
  expect(response.headers()['x-correlation-id']).toBeTruthy();
});
