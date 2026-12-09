import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import { aDetail } from '../../test/documentFixtures';
import { renderWithQueryClient } from '../../test/renderWithQueryClient';
import { DocumentDetails } from './DocumentDetails';

describe('DocumentDetails', () => {
  it('asks about each value it could not read clearly', () => {
    renderWithQueryClient(<DocumentDetails document={aDetail({ status: 'NEEDS_REVIEW' })} />);

    expect(screen.getByText(/could not read one value clearly/i)).toBeInTheDocument();
    expect(screen.getByText(/I read the total tax deducted as/i)).toBeInTheDocument();
  });

  it('stops asking once the user says the value is right', async () => {
    const user = userEvent.setup();
    renderWithQueryClient(<DocumentDetails document={aDetail({ status: 'NEEDS_REVIEW' })} />);

    await user.click(screen.getByRole('button', { name: 'Yes' }));

    expect(screen.queryByText(/could not read/i)).not.toBeInTheDocument();
  });

  it('opens the value for editing when the user says it is wrong', async () => {
    const user = userEvent.setup();
    renderWithQueryClient(<DocumentDetails document={aDetail({ status: 'NEEDS_REVIEW' })} />);

    await user.click(screen.getByRole('button', { name: 'No, fix it' }));

    expect(screen.getByLabelText(/New value for Total tax deducted/i)).toBeInTheDocument();
  });

  it('asks nothing about a confirmed document', () => {
    renderWithQueryClient(<DocumentDetails document={aDetail({ status: 'EXTRACTED' })} />);

    expect(screen.queryByText(/could not read/i)).not.toBeInTheDocument();
  });
});
