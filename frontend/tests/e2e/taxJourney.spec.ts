import { readFileSync } from 'node:fs';
import path from 'node:path';

import { expect, test, type Page } from '@playwright/test';

import { signedInWithConsent } from './support/accounts';
import { DEMO } from './support/documents';

// UC-10 and UC-11 end to end with the real worker, retrieval and masking. The
// language model replays replies Gemini really gave (backend/tests/fixtures/llm),
// so the run is repeatable without a key. Brief section 1's acceptance run, M5:
// the demo question gets the same verified answer and sources in English, Urdu
// and Roman Urdu; the unsupported question is escalated, never answered; and the
// same salary is taxed differently under each tax year's law.
interface DemoQuestions {
  supported: { tax_year: number; variants: Record<string, string> };
  unsupported: { tax_year: number; variants: Record<string, string> };
}

const QUESTIONS = JSON.parse(
  readFileSync(path.join(DEMO, 'questions.json'), 'utf-8'),
) as DemoQuestions;
const ANSWER_TIMEOUT_MS = 120_000;
const DISCLAIMER = /decision support, not legal or tax advice/;

async function ask(page: Page, question: string, taxYear: number): Promise<void> {
  await page.goto('/ask');
  await page.getByLabel('Your question').fill(question);
  await page.getByLabel('Tax year').selectOption(String(taxYear));
  await page.getByRole('button', { name: 'Ask' }).click();
  // The outcome heading appears once the worker has finished with the question.
  await expect(
    page.getByRole('article', { name: 'Question' }).getByRole('heading', { level: 2 }),
  ).toBeVisible({
    timeout: ANSWER_TIMEOUT_MS,
  });
}

async function sources(page: Page): Promise<string[]> {
  const links = page.getByRole('list', { name: 'Sources' }).getByRole('link');
  return (await links.allTextContents()).sort();
}

test('the demo question is answered alike in three languages; the unsupported one escalates', async ({
  page,
  request,
}) => {
  test.setTimeout(6 * ANSWER_TIMEOUT_MS);
  await signedInWithConsent(page, request);
  const { supported, unsupported } = QUESTIONS;

  const cited: Record<string, string[]> = {};
  for (const [language, question] of Object.entries(supported.variants)) {
    await ask(page, question, supported.tax_year);
    await expect(page.getByRole('heading', { name: 'Verified answer' })).toBeVisible();
    await expect(page.getByText(/^Confidence: \d+%/)).toBeVisible();
    await expect(page.getByText(DISCLAIMER)).toBeVisible();
    cited[language] = await sources(page);
  }
  expect(cited.EN?.length).toBeGreaterThan(0);
  expect(cited.UR).toEqual(cited.EN);
  expect(cited.ROMAN_UR).toEqual(cited.EN);

  await ask(page, unsupported.variants.EN ?? '', unsupported.tax_year);
  await expect(
    page.getByRole('heading', { name: 'FinBot could not verify an answer' }),
  ).toBeVisible();
  await expect(page.getByRole('list', { name: 'Law FinBot found' })).toBeVisible();
  await expect(page.getByText(/A case summary has been saved/)).toBeVisible();
});

test('the same salary is taxed by each tax year’s own law', async ({ page, request }) => {
  test.setTimeout(4 * ANSWER_TIMEOUT_MS);
  await signedInWithConsent(page, request);

  for (const [taxYear, tax] of [
    ['2026', 'Rs 466,000.00'],
    ['2027', 'Rs 416,000.00'],
  ] as const) {
    await page.goto(`/calculate?tax_year=${taxYear}`);
    await page.getByLabel('Taxable income for the tax year (Rs.)').fill('3600000');
    await page.getByRole('radio', { name: 'Yes' }).check();
    await page.getByRole('button', { name: 'Calculate' }).click();
    await expect(page.getByText(`Income tax for tax year ${taxYear}: ${tax}`)).toBeVisible({
      timeout: ANSWER_TIMEOUT_MS,
    });
    await expect(page.getByRole('table', { name: 'How it was calculated' })).toBeVisible();
    await expect(page.getByText(new RegExp(`version ty${taxYear}_v1`))).toBeVisible();
    await expect(page.getByRole('list', { name: 'Provisions applied' })).toBeVisible();
  }
});
