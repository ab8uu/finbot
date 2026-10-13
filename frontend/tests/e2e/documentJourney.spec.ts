import path from 'node:path';

import { expect, test } from '@playwright/test';

import { signedInWithConsent } from './support/accounts';

// UC-04 to UC-06 end to end with the real worker and the real local models:
// the demo certificate is uploaded, read, masked and extracted; its smudged
// total is flagged; the user corrects it beside its region and confirms.
const CERTIFICATE = path.resolve(
  import.meta.dirname,
  '../../../backend/tests/fixtures/demo/documents/salary_certificate_en.pdf',
);
// Generous: a cold worker loads the models before reading the first page on a CI CPU.
const PROCESSING_TIMEOUT_MS = 240_000;

test('upload a certificate, correct the flagged value and confirm', async ({ page, request }) => {
  test.setTimeout(PROCESSING_TIMEOUT_MS + 60_000);
  await signedInWithConsent(page, request);

  await page.getByRole('link', { name: 'Documents' }).click();
  await page.getByLabel('Tax year').selectOption('2026');
  await page.getByLabel('Certificate file').setInputFiles(CERTIFICATE);
  await page.getByRole('button', { name: 'Upload' }).click();
  await expect(page.getByText(/FinBot is reading it now/)).toBeVisible();

  await page.getByRole('link', { name: 'Salary certificate, tax year 2026' }).click();
  await expect(page.getByText('Needs your review')).toBeVisible({ timeout: PROCESSING_TIMEOUT_MS });

  await expect(page.getByRole('heading', { name: 'Total tax deducted' })).toBeVisible();
  await expect(page.getByRole('img', { name: 'Page 1 of the document' })).toBeVisible();
  await expect(page.getByRole('button', { name: /CNIC: •••• 92-5/ })).toBeVisible();

  await page.getByLabel('Correct value').fill('466,000');
  await page.getByRole('button', { name: 'Check value' }).click();
  await expect(page.getByText('Accepted as 466000.00.')).toBeVisible();
  await page.getByRole('button', { name: 'Use this value' }).click();
  await page.getByRole('button', { name: 'Confirm the record with 1 correction' }).click();

  await expect(page.getByText('The record has been confirmed.')).toBeVisible();
  await expect(page.getByText('Confirmed', { exact: true })).toBeVisible();
});
