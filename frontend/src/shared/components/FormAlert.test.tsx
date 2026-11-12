import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import { FormAlert } from './FormAlert';

describe('FormAlert', () => {
  it('can be dismissed, and a different message shows again', async () => {
    const { rerender } = render(<FormAlert tone="error">Something went wrong.</FormAlert>);

    await userEvent.click(screen.getByRole('button', { name: 'Dismiss' }));
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();

    rerender(<FormAlert tone="error">The model is unavailable.</FormAlert>);
    expect(screen.getByRole('alert')).toHaveTextContent('The model is unavailable.');
  });
});
