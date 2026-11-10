import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { aQuestion, anEvidence, CONVERSATION_ID, DISCLAIMER } from '../../../test/taxFixtures';
import { AskPage } from './AskPage';

const QUESTIONS_URL = '/api/v1/tax-questions';
const CONVERSATION_URL = `/api/v1/tax-conversations/${CONVERSATION_ID}`;

function renderConversation() {
  return renderAtRoute('/ask', <AskPage />, { at: `/ask?conversation=${CONVERSATION_ID}` });
}

describe('AskPage', () => {
  it('sends the question with its tax year and follows the new conversation', async () => {
    let sent: unknown;
    server.use(
      http.post(QUESTIONS_URL, async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(aQuestion({ status: 'QUEUED', outcome: null }), { status: 202 });
      }),
      http.get(CONVERSATION_URL, () => HttpResponse.json([aQuestion()])),
    );
    const { router } = renderAtRoute('/ask', <AskPage />);

    await userEvent.type(screen.getByLabelText('Your question'), 'Who deducts my tax?');
    await userEvent.selectOptions(screen.getByLabelText('Tax year'), '2026');
    await userEvent.click(screen.getByRole('button', { name: 'Ask' }));

    await waitFor(() => {
      expect(router.state.location.search).toBe(`?conversation=${CONVERSATION_ID}`);
    });
    expect(sent).toEqual({
      question: 'Who deducts my tax?',
      tax_year: 2026,
      conversation_id: null,
    });
    expect(
      await screen.findByText('Your employer deducts it when paying your salary.'),
    ).toBeInTheDocument();
  });

  it('shows a verified answer with its confidence, sources, date and the disclaimer', async () => {
    server.use(http.get(CONVERSATION_URL, () => HttpResponse.json([aQuestion()])));

    renderConversation();

    expect(await screen.findByText('Verified answer')).toBeInTheDocument();
    expect(
      screen.getByText('Confidence: 100% of its claims were verified against the law.'),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('link', { name: 'Income Tax Ordinance, 2001, Section 149(1)' }),
    ).toHaveAttribute('href', 'https://download1.fbr.gov.pk/Docs/ITO2001.pdf');
    expect(
      screen.getByText(
        'The law as it stood on 2026-06-30, the last day of the tax year you chose.',
      ),
    ).toBeInTheDocument();
    expect(screen.getByText(DISCLAIMER)).toBeInTheDocument();
  });

  it('sends a follow-up in the same conversation', async () => {
    let sent: unknown;
    server.use(
      http.get(CONVERSATION_URL, () => HttpResponse.json([aQuestion()])),
      http.post(QUESTIONS_URL, async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(aQuestion({ status: 'QUEUED' }), { status: 202 });
      }),
    );
    renderConversation();

    await userEvent.type(await screen.findByLabelText('Ask a follow-up question'), 'And when?');
    await userEvent.click(screen.getByRole('button', { name: 'Ask' }));

    await waitFor(() => {
      expect(sent).toEqual({
        question: 'And when?',
        tax_year: null,
        conversation_id: CONVERSATION_ID,
      });
    });
  });

  it('never shows an escalated draft, only the law found and the case summary note', async () => {
    server.use(
      http.get(CONVERSATION_URL, () =>
        HttpResponse.json([
          aQuestion({
            outcome: 'ESCALATED_UNSUPPORTED',
            support_status: 'ESCALATED',
            answer: null,
            confidence: 0.5,
            citations: [],
            evidence: [anEvidence()],
            case_summary: { reason: 'claims_not_supported' },
          }),
        ]),
      ),
    );

    renderConversation();

    expect(await screen.findByText('FinBot could not verify an answer')).toBeInTheDocument();
    expect(screen.getByRole('list', { name: 'Law FinBot found' })).toBeInTheDocument();
    expect(screen.getByText(/A case summary has been saved/)).toBeInTheDocument();
    expect(screen.queryByText(/Confidence/)).not.toBeInTheDocument();
  });

  it('says when a question is outside what FinBot can answer', async () => {
    server.use(
      http.get(CONVERSATION_URL, () =>
        HttpResponse.json([
          aQuestion({
            outcome: 'OUT_OF_SCOPE',
            support_status: null,
            answer: null,
            citations: [],
            case_summary: { reason: 'no_relevant_evidence' },
          }),
        ]),
      ),
    );

    renderConversation();

    expect(await screen.findByText('Outside what FinBot can answer')).toBeInTheDocument();
    expect(screen.getByText('No relevant provision was found.')).toBeInTheDocument();
  });

  it('notes a partial search and offers the calculation a question asks for', async () => {
    server.use(
      http.get(CONVERSATION_URL, () =>
        HttpResponse.json([
          aQuestion({
            outcome: 'DEGRADED_RETRIEVAL',
            retrieval_mode: 'DEGRADED_NO_VECTOR',
            calculation_offer: { rule_id: 'salary_tax', tax_year: 2026 },
          }),
        ]),
      ),
    );

    renderConversation();

    expect(await screen.findByText(/looked the law up by topic only/)).toBeInTheDocument();
    expect(
      screen.getByRole('link', { name: 'Calculate the figure with FinBot’s tested rule' }),
    ).toHaveAttribute('href', '/calculate?tax_year=2026');
  });

  it('says it is still working and why a question failed', async () => {
    server.use(
      http.get(CONVERSATION_URL, () =>
        HttpResponse.json([
          aQuestion({ status: 'RUNNING', outcome: null, answer: null, question: null }),
          aQuestion({
            query_id: 'f0000000-0000-4000-8000-000000000000',
            status: 'FAILED',
            outcome: null,
            failure_reason: 'masking_failed',
          }),
        ]),
      ),
    );

    renderConversation();

    expect(
      await screen.findByText('Reading the law and checking every claim…'),
    ).toBeInTheDocument();
    expect(screen.getByText(/could not safely remove personal details/)).toBeInTheDocument();
  });

  it('explains a refused question', async () => {
    server.use(
      http.post(QUESTIONS_URL, () =>
        HttpResponse.json(
          {
            type: 'urn:finbot:problem:request.validation_failed',
            title: 'Unprocessable',
            status: 422,
            code: 'request.validation_failed',
            errors: [{ location: ['body', 'question'], message: 'required', type: 'required' }],
          },
          { status: 422, headers: { 'Content-Type': 'application/problem+json' } },
        ),
      ),
    );
    renderAtRoute('/ask', <AskPage />);

    await userEvent.click(screen.getByRole('button', { name: 'Ask' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('This field is required.');
  });
});
