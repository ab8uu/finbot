import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { ItemActions } from './ItemActions';

const item = {
  item_id: 'i1',
  kind: 'DOCUMENT' as const,
  subject_id: 'd1',
  created_at: new Date().toISOString(),
};

async function choose(action: RegExp) {
  await userEvent.click(screen.getByRole('button', { name: 'Options for this document' }));
  await userEvent.click(screen.getByRole('menuitemradio', { name: action }));
}

describe('ItemActions', () => {
  it('removes from the chat at once, and deletes only after confirming', async () => {
    const onRemove = vi.fn();
    const onDelete = vi.fn();
    render(
      <ItemActions item={item} busy={false} onRemove={onRemove} onDelete={onDelete}>
        <p>card</p>
      </ItemActions>,
    );

    await choose(/^Remove from chat/);
    expect(onRemove).toHaveBeenCalledOnce();

    await choose(/^Delete permanently/);
    expect(onDelete).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole('button', { name: 'Delete' }));
    expect(onDelete).toHaveBeenCalledOnce();
  });

  it('offers only removal when the work cannot be erased', async () => {
    render(
      <ItemActions item={item} busy={false} onRemove={vi.fn()}>
        <p>card</p>
      </ItemActions>,
    );
    await userEvent.click(screen.getByRole('button', { name: 'Options for this document' }));
    expect(screen.queryByRole('menuitemradio', { name: /Delete/ })).toBeNull();
  });
});
