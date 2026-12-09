import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { ChatCard } from './ChatCard';

describe('ChatCard', () => {
  it('offers a small download button when the card has a report', async () => {
    const download = vi.fn(() => Promise.resolve());
    render(
      <ChatCard
        icon={null}
        kind="Reconciliation"
        title="t"
        status="Done"
        tone="done"
        download={download}
      />,
    );

    await userEvent
      .setup()
      .click(screen.getByRole('button', { name: /download the reconciliation report/i }));

    expect(download).toHaveBeenCalledOnce();
  });

  it('has no download button without a report', () => {
    render(<ChatCard icon={null} kind="Document" title="t" status="Reading" tone="working" />);

    expect(screen.queryByRole('button', { name: /download/i })).not.toBeInTheDocument();
  });
});
