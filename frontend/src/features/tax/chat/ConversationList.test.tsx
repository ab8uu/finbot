import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it } from 'vitest';

import { renderAtRoute } from '../../../test/renderWithProviders';
import { server } from '../../../test/setup';
import { ConversationList } from './ConversationList';

const now = new Date().toISOString();
let history = [
  { conversation_id: 'a', title: 'Who deducts tax on my salary?', last_activity_at: now },
  { conversation_id: 'b', title: 'Is there a surcharge in 2027?', last_activity_at: now },
];

function links() {
  const list = screen.getByRole('navigation', { name: 'Conversations' });
  return within(list)
    .getAllByRole('link')
    .map((link) => link.textContent);
}

async function choose(title: string, action: string) {
  await userEvent.click(await screen.findByRole('button', { name: `Options for ${title}` }));
  await userEvent.click(screen.getByRole('menuitemradio', { name: new RegExp(`^${action}`) }));
}

describe('ConversationList', () => {
  beforeEach(() => {
    window.localStorage.clear();
    history = [
      { conversation_id: 'a', title: 'Who deducts tax on my salary?', last_activity_at: now },
      { conversation_id: 'b', title: 'Is there a surcharge in 2027?', last_activity_at: now },
    ];
    server.use(http.get('/api/v1/conversations', () => HttpResponse.json(history)));
  });

  it('filters chats as the search is typed', async () => {
    renderAtRoute('/', <ConversationList />);

    await userEvent.type(await screen.findByLabelText('Search chats'), 'surcharge');

    expect(links()).toEqual(['Is there a surcharge in 2027?']);
  });

  it('keeps a pinned chat at the top, under Pinned', async () => {
    renderAtRoute('/', <ConversationList />);

    await choose('Is there a surcharge in 2027?', 'Pin');

    const pinned = screen.getByRole('heading', { name: 'Pinned' }).closest('section');
    expect(pinned).not.toBeNull();
    expect(within(pinned as HTMLElement).getByRole('link')).toHaveTextContent(
      'Is there a surcharge in 2027?',
    );
  });

  it('renames a chat', async () => {
    let sent: unknown;
    server.use(
      http.patch('/api/v1/conversations/a', async ({ request }) => {
        sent = await request.json();
        history = history.map((c) =>
          c.conversation_id === 'a' ? { ...c, title: 'My salary' } : c,
        );
        return HttpResponse.json(history[0]);
      }),
    );
    renderAtRoute('/', <ConversationList />);

    await choose('Who deducts tax on my salary?', 'Rename');
    const box = screen.getByLabelText('New name for Who deducts tax on my salary?');
    await userEvent.clear(box);
    await userEvent.type(box, 'My salary{Enter}');

    expect(sent).toEqual({ title: 'My salary' });
    expect(await screen.findByRole('link', { name: /My salary/ })).toBeInTheDocument();
  });

  it('deletes a chat after confirming', async () => {
    server.use(
      http.delete('/api/v1/conversations/b', () => {
        history = history.filter((c) => c.conversation_id !== 'b');
        return new HttpResponse(null, { status: 204 });
      }),
    );
    renderAtRoute('/', <ConversationList />);

    await choose('Is there a surcharge in 2027?', 'Delete');
    await userEvent.click(screen.getByRole('button', { name: 'Delete' }));

    await screen.findByText('Who deducts tax on my salary?');
    await expect.poll(links).toEqual(['Who deducts tax on my salary?']);
  });
});
