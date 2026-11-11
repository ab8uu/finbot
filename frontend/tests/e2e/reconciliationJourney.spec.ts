import path from 'node:path';

import { expect, test } from '@playwright/test';

import { signedInWithConsent } from './support/accounts';
import { confirmDemoCertificate, DEMO, PROCESSING_TIMEOUT_MS } from './support/documents';

// UC-07 to UC-09 end to end with the real worker and models, on the demo
// files: the bank statement is imported against the confirmed certificate,
// the run finds exactly the three planted discrepancies (the employer's
// "PVT LTD" spelling must still match), and the user accepts one and
// escalates another. Brief section 1's acceptance run, M3 part.
const STATEMENT = path.join(DEMO, 'transactions', 'bank_statement_ty2026.csv');
const RUN_TIMEOUT_MS = 120_000;

test('import the statement, reconcile it and decide two findings', async ({ page, request }) => {
  test.setTimeout(PROCESSING_TIMEOUT_MS + RUN_TIMEOUT_MS + 120_000);
  await signedInWithConsent(page, request);
  await confirmDemoCertificate(page);

  await page.getByRole('link', { name: 'Transactions' }).click();
  await page.getByLabel('Record file').setInputFiles(STATEMENT);
  await page.getByRole('button', { name: 'Upload' }).click();
  await expect(page.getByLabel('Amount (required)')).toHaveValue('Amount (PKR)');
  await expect(page.getByLabel('How dates are written')).toHaveValue('DD/MM/YYYY');
  await page.getByRole('button', { name: 'Confirm columns and import' }).click();
  await expect(page.getByText('Imported 36 rows; 0 could not be imported.')).toBeVisible({
    timeout: RUN_TIMEOUT_MS,
  });

  await page.getByRole('link', { name: 'Reconciliation', exact: true }).click();
  await page.getByLabel('Salary certificate, tax year 2026').check();
  await page.getByLabel('bank_statement_ty2026.csv (36 records)').check();
  await page.getByRole('button', { name: 'Run reconciliation' }).click();
  await expect(page.getByText('Potential discrepancies to review (3)')).toBeVisible({
    timeout: RUN_TIMEOUT_MS,
  });
  await expect(page.getByText('11 of 12 expected entries were paired')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Missing credit - November 2025' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Amount differs - March 2026' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Duplicate record - January 2026' })).toBeVisible();

  await page.getByRole('link', { name: 'Amount differs - March 2026' }).click();
  await expect(page.getByText(/Rs 10,000.00 less than the certified net pay/)).toBeVisible();
  await expect(page.getByRole('table', { name: 'Records compared' })).toContainText('SAL-2026-03');
  await page.getByLabel('Why is it expected?').fill('Rs 10,000 advance recovered in March.');
  await page.getByRole('button', { name: 'Accept with this reason' }).click();
  await expect(page.getByText('Potential discrepancies to review (3)')).toBeVisible();

  await page.getByRole('link', { name: 'Missing credit - November 2025' }).click();
  await page.getByRole('button', { name: 'Escalate this finding' }).click();
  await expect(page.getByText('Escalated')).toBeVisible();
  await expect(page.getByText('Accepted as expected')).toBeVisible();
});
