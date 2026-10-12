import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { TextField } from './TextField';

describe('TextField', () => {
  it('is reachable by its label', () => {
    render(<TextField label="Email" />);

    expect(screen.getByLabelText('Email')).toBeInTheDocument();
  });

  it('links its error so screen readers announce it with the field', () => {
    render(<TextField label="Email" error="Enter a valid email address." />);

    const input = screen.getByLabelText('Email');
    expect(input).toHaveAttribute('aria-invalid', 'true');
    expect(input).toHaveAccessibleDescription('Enter a valid email address.');
  });

  it('describes the field with its hint and its error together', () => {
    render(<TextField label="Password" hint="At least 12 characters." error="Too short." />);

    expect(screen.getByLabelText('Password')).toHaveAccessibleDescription(
      'At least 12 characters. Too short.',
    );
  });
});
