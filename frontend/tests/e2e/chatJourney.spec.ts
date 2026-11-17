import path from 'node:path';

import { expect, test } from '@playwright/test';

import { signedInWithConsent } from './support/accounts';

// The chat-first flow end to end: everything is done from the one chat box and
// stays in the conversation. A calculation from typed words, a certificate
// uploaded through +, then the chat renamed and deleted from the sidebar.
const CERTIFICATE = path.resolve(
  import.meta.dirname,
  '../../../backend/tests/fixtures/demo/documents/salary_certificate_en.pdf',
);
const WORK_TIMEOUT_MS = 240_000;

test('calculate and upload from the chat, then rename and delete it', async ({ page, request }) => {
  test.setTimeout(WORK_TIMEOUT_MS + 90_000);
  await signedInWithConsent(page, request);
  await page.goto('/');

  // Calculate mode reads the income from the sentence.
  await page.getByRole('button', { name: /What is this message for/ }).click();
  await page.getByRole('menuitemradio', { name: /Calculate my tax/ }).click();
  await page.getByRole('button', { name: 'Tax year', exact: true }).click();
  await page.getByRole('menuitemradio', { name: /Tax year 2026/ }).click();
  await page.getByLabel('Your question').fill('Tax on a salary of 36 lakh');
  await page.getByLabel('Your question').press('Enter');
  await expect(page).toHaveURL(/\/c\//);
  const calculation = page.getByRole('article', { name: 'Tax calculation' });
  await expect(calculation.getByText('Calculated', { exact: true })).toBeVisible({
    timeout: WORK_TIMEOUT_MS,
  });
  await expect(calculation.getByText('Income tax', { exact: true })).toBeVisible();
  // The year chosen in the composer is the year calculated: Rs 466,000 for TY2026.
  await expect(calculation.getByText('Rs 466,000.00').first()).toBeVisible();

  // The + menu adds a certificate; Send uploads it into the same chat.
  await page.getByRole('button', { name: 'Add to the chat' }).click();
  const chooser = page.waitForEvent('filechooser');
  await page
    .getByRole('menuitemradio', { name: /Salary certificate/ })
    .first()
    .click();
  await (await chooser).setFiles(CERTIFICATE);
  // It waits in the composer until the message is sent.
  const tray = page.getByRole('list', { name: 'Files to send' });
  await expect(tray.getByText('salary_certificate_en.pdf')).toBeVisible();
  await expect(page.getByRole('article', { name: 'Document' })).toHaveCount(0);
  await page.getByRole('button', { name: /^Send/ }).click();
  await expect(tray).toHaveCount(0);
  const document = page.getByRole('article', { name: 'Document' });
  await expect(document).toBeVisible();
  await expect(document.getByText('Review the values')).toBeVisible({ timeout: WORK_TIMEOUT_MS });

  // The chat is titled by its first piece of work, and can be renamed and deleted.
  const sidebar = page.getByRole('navigation', { name: 'Conversations' });
  await sidebar.hover();
  await page.getByRole('button', { name: 'Options for Tax calculation' }).click();
  await page.getByRole('menuitemradio', { name: 'Rename' }).click();
  await page.getByLabel('New name for Tax calculation').fill('My 2026 salary');
  await page.getByLabel('New name for Tax calculation').press('Enter');
  await expect(sidebar.getByRole('link', { name: 'My 2026 salary' })).toBeVisible();

  await page.getByRole('button', { name: 'Options for My 2026 salary' }).click();
  await page.getByRole('menuitemradio', { name: 'Delete' }).click();
  await page.getByRole('button', { name: 'Delete', exact: true }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByText('No chats yet')).toBeVisible();
});
