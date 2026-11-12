import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it } from 'vitest';

import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { ConversationList } from './ConversationList';

const asked = new Date().toISOString();

function question(conversation: string, text: string) {
  return {
    query_id: `${conversation}-q`,
    conversation_id: conversation,
    status: 'COMPLETED',
    question: text,
    outcome: 'ANSWERED',
    asked_at: asked,
  };
}

describe('ConversationList', () => {
  beforeEach(() => {
    window.localStorage.clear();
    server.use(
      http.get('/api/v1/tax-questions', () =>
        HttpResponse.json([
          question('a', 'Who deducts tax on my salary?'),
          question('b', 'Is there a surcharge in 2027?'),
        ]),
      ),
    );
  });

  it('filters chats as the search is typed', async () => {
    renderAtRoute('/', <ConversationList />);

    await userEvent.type(await screen.findByLabelText('Search chats'), 'surcharge');

    const list = screen.getByRole('navigation', { name: 'Conversations' });
    expect(
      within(list)
        .getAllByRole('link')
        .map((link) => link.textContent),
    ).toEqual(['Is there a surcharge in 2027?']);
  });

  it('keeps a pinned chat at the top, under Pinned', async () => {
    renderAtRoute('/', <ConversationList />);

    await userEvent.click(
      await screen.findByRole('button', { name: 'Pin Is there a surcharge in 2027?' }),
    );

    const pinned = screen.getByRole('heading', { name: 'Pinned' }).closest('section');
    expect(pinned).not.toBeNull();
    expect(within(pinned as HTMLElement).getByRole('link')).toHaveTextContent(
      'Is there a surcharge in 2027?',
    );
  });
});
