// Document steps shared by the journeys that need a confirmed certificate.
import path from 'node:path';

import { expect, type Page } from '@playwright/test';

export const DEMO = path.resolve(import.meta.dirname, '../../../../backend/tests/fixtures/demo');
export const CERTIFICATE = path.join(DEMO, 'documents', 'salary_certificate_en.pdf');
// Generous: a cold worker loads the models before reading the first page on a CI CPU.
export const PROCESSING_TIMEOUT_MS = 240_000;

/** UC-04 and UC-06: upload the demo certificate, correct its smudged total and confirm it. */
export async function confirmDemoCertificate(page: Page): Promise<void> {
  await page.getByRole('link', { name: 'Documents' }).click();
  await page.getByLabel('Tax year').selectOption('2026');
  await page.getByLabel('Certificate file').setInputFiles(CERTIFICATE);
  await page.getByRole('button', { name: 'Upload' }).click();
  await page.getByRole('link', { name: 'Salary certificate, tax year 2026' }).click();
  await expect(page.getByText('Needs your review')).toBeVisible({ timeout: PROCESSING_TIMEOUT_MS });
  await page.getByLabel('Correct value').fill('466,000');
  await page.getByRole('button', { name: 'Check value' }).click();
  await page.getByRole('button', { name: 'Use this value' }).click();
  await page.getByRole('button', { name: 'Confirm the record with 1 correction' }).click();
  await expect(page.getByText('The record has been confirmed.')).toBeVisible();
}
