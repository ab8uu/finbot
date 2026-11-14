import { act, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { SidePanel, SidePanelProvider } from '../../../shared/panel/SidePanel';
import { sessionStore } from '../../../shared/session/sessionStore';
import { renderAtRoute } from '../../../test/renderWithProviders';
import { aSession } from '../../../test/sessionFixtures';
import { server } from '../../../test/setup';
import {
  aCalculation,
  aQuestion,
  anEvidence,
  CALCULATION_ID,
  CONVERSATION_ID,
} from '../../../test/taxFixtures';
import { ChatPage } from './ChatPage';
import { groupByDate, summarise } from './conversations';
import { currentTaxYear } from './income';

const CONVERSATION_URL = `/api/v1/tax-conversations/${CONVERSATION_ID}`;

function renderChat(at: string) {
  act(() => {
    sessionStore.start(aSession());
  });
  return renderAtRoute(
    '/c/:conversationId',
    <SidePanelProvider>
      <ChatPage />
      <SidePanel />
    </SidePanelProvider>,
    { at, routes: [{ path: '/', element: <ChatPage /> }] },
  );
}

describe('ChatPage', () => {
  it('greets a new chat by name, with suggestions in three languages', async () => {
    act(() => {
      sessionStore.start(aSession());
    });
    renderAtRoute('/', <ChatPage />);

    expect(await screen.findByText('Hello, Areeb')).toBeInTheDocument();
    expect(screen.getByRole('list', { name: 'Suggestions' }).children).toHaveLength(4);
  });

  it('asks on Enter and opens the new conversation', async () => {
    let sent: unknown;
    server.use(
      http.post('/api/v1/tax-questions', async ({ request }) => {
        sent = await request.json();
        return HttpResponse.json(aQuestion({ status: 'QUEUED', outcome: null }), { status: 202 });
      }),
      http.get('/api/v1/conversations', () => HttpResponse.json([])),
      http.get(CONVERSATION_URL, () => HttpResponse.json([aQuestion()])),
    );
    act(() => {
      sessionStore.start(aSession());
    });
    const { router } = renderAtRoute('/', <ChatPage />, {
      routes: [{ path: '/c/:conversationId', element: <p>conversation</p> }],
    });

    await userEvent.type(screen.getByLabelText('Your question'), 'Who deducts my tax?{Enter}');

    expect(await screen.findByText('conversation')).toBeInTheDocument();
    expect(router.state.location.pathname).toBe(`/c/${CONVERSATION_ID}`);
    expect(sent).toEqual({
      question: 'Who deducts my tax?',
      tax_year: null,
      conversation_id: null,
    });
  });

  it('shows FinBot working through its stages while the answer is prepared', async () => {
    server.use(
      http.get(CONVERSATION_URL, () =>
        HttpResponse.json([aQuestion({ status: 'RUNNING', outcome: null, answer: null })]),
      ),
    );
    renderChat(`/c/${CONVERSATION_ID}`);

    expect(await screen.findByText('Understanding your question…')).toBeInTheDocument();
    expect(screen.getByText('Checking every claim against the law')).toBeInTheDocument();
  });

  it('shows a verified answer whose sources open beside the chat', async () => {
    server.use(
      http.get(CONVERSATION_URL, () =>
        HttpResponse.json([aQuestion({ citations: [anEvidence()] })]),
      ),
    );
    renderChat(`/c/${CONVERSATION_ID}`);

    expect(await screen.findByText('Verified answer')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /Section 149\(1\)/ }));

    const panel = await screen.findByRole('complementary', { name: 'Section 149(1)' });
    expect(panel).toHaveTextContent('Every person responsible for paying salary');
    expect(screen.getByRole('link', { name: /Open the official text/ })).toHaveAttribute(
      'href',
      'https://download1.fbr.gov.pk/Docs/ITO2001.pdf',
    );
  });

  it('shows a general reply to a greeting, labelled as not checked against the law', async () => {
    server.use(
      http.get(CONVERSATION_URL, () =>
        HttpResponse.json([
          aQuestion({
            question: 'hello',
            outcome: 'GENERAL_REPLY',
            support_status: null,
            confidence: null,
            answer: 'Hello! How can I help with your taxes?',
            citations: [],
          }),
        ]),
      ),
    );
    renderChat(`/c/${CONVERSATION_ID}`);

    expect(await screen.findByText('Hello! How can I help with your taxes?')).toBeInTheDocument();
    expect(screen.getByText(/not checked against the law/)).toBeInTheDocument();
    expect(screen.queryByText('Verified answer')).not.toBeInTheDocument();
  });

  it('never shows a generated answer that verification did not support', async () => {
    server.use(
      http.get(CONVERSATION_URL, () =>
        HttpResponse.json([
          aQuestion({
            outcome: 'ESCALATED_UNSUPPORTED',
            support_status: 'ESCALATED',
            answer: 'An unverified draft',
            evidence: [anEvidence()],
            citations: [],
          }),
        ]),
      ),
    );
    renderChat(`/c/${CONVERSATION_ID}`);

    expect(await screen.findByText('FinBot could not verify an answer')).toBeInTheDocument();
    expect(screen.queryByText('An unverified draft')).not.toBeInTheDocument();
    expect(screen.getByRole('list', { name: 'Law FinBot found' })).toBeInTheDocument();
  });
});

describe('ChatPage work from the chat box', () => {
  async function chooseMode(label: string) {
    await userEvent.click(screen.getByRole('button', { name: /What is this message for/ }));
    await userEvent.click(screen.getByRole('menuitemradio', { name: new RegExp(label) }));
  }

  it('calculates from the income typed, in a new chat, and shows the result there', async () => {
    let calculated: unknown;
    let linked: unknown;
    server.use(
      http.post('/api/v1/conversations', () =>
        HttpResponse.json(
          { conversation_id: CONVERSATION_ID, created_at: '2026-11-12T10:00:00Z' },
          { status: 201 },
        ),
      ),
      http.post('/api/v1/tax-calculations', async ({ request }) => {
        calculated = await request.json();
        return HttpResponse.json(aCalculation({ status: 'QUEUED', outcome: null }), {
          status: 202,
        });
      }),
      http.post(`/api/v1/conversations/${CONVERSATION_ID}/items`, async ({ request }) => {
        linked = await request.json();
        return HttpResponse.json(
          {
            item_id: 'i',
            kind: 'TAX_CALCULATION',
            subject_id: CALCULATION_ID,
            created_at: '2026-11-12T10:00:01Z',
          },
          { status: 201 },
        );
      }),
      http.get('/api/v1/conversations', () => HttpResponse.json([])),
    );
    act(() => {
      sessionStore.start(aSession());
    });
    const { router } = renderAtRoute('/', <ChatPage />, {
      routes: [{ path: '/c/:conversationId', element: <p>conversation</p> }],
    });

    await chooseMode('Calculate my tax');
    await userEvent.type(screen.getByLabelText('Your question'), 'I earn 1.5 lakh a month{Enter}');

    expect(await screen.findByText('conversation')).toBeInTheDocument();
    expect(router.state.location.pathname).toBe(`/c/${CONVERSATION_ID}`);
    expect(calculated).toMatchObject({
      rule_id: 'salary_tax',
      tax_year: currentTaxYear(),
      taxable_income: '1800000',
    });
    expect(linked).toEqual({ kind: 'TAX_CALCULATION', subject_id: CALCULATION_ID });
  });

  it('asks for an income when none was typed', async () => {
    act(() => {
      sessionStore.start(aSession());
    });
    renderAtRoute('/', <ChatPage />);

    await chooseMode('Calculate my tax');
    await userEvent.type(screen.getByLabelText('Your question'), 'how much do I owe?{Enter}');

    expect(await screen.findByRole('alert')).toHaveTextContent('Tell me the income');
  });

  it('shows a calculation linked to the chat among its questions', async () => {
    server.use(
      http.get(CONVERSATION_URL, () => HttpResponse.json([aQuestion()])),
      http.get(`/api/v1/conversations/${CONVERSATION_ID}/items`, () =>
        HttpResponse.json([
          {
            item_id: 'i',
            kind: 'TAX_CALCULATION',
            subject_id: CALCULATION_ID,
            created_at: '2030-01-01T00:00:00Z',
          },
        ]),
      ),
      http.get(`/api/v1/tax-calculations/${CALCULATION_ID}`, () =>
        HttpResponse.json(aCalculation()),
      ),
    );
    renderChat(`/c/${CONVERSATION_ID}`);

    const card = await screen.findByRole('article', { name: 'Tax calculation' });
    expect(await within(card).findByText('Calculated')).toBeInTheDocument();
  });
});

describe('conversation history', () => {
  it('lists the server titles and groups them by date', () => {
    const now = new Date('2026-11-12T12:00:00');
    const summaries = summarise([
      { conversation_id: 'a', title: 'First question', last_activity_at: '2026-11-12T10:00:00' },
      { conversation_id: 'b', title: 'Older one', last_activity_at: '2026-11-01T10:00:00' },
    ]);

    const groups = groupByDate(summaries, now);

    expect(groups.map((g) => [g.label, g.conversations.map((c) => c.title)])).toEqual([
      ['Today', ['First question']],
      ['Older', ['Older one']],
    ]);
  });
});
