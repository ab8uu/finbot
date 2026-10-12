import { screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { server } from '../test/setup';
import { renderWithQueryClient } from '../test/renderWithQueryClient';
import { HomeRoute } from './HomeRoute';

describe('HomeRoute', () => {
  it('renders the FinBot heading', () => {
    server.use(
      http.get('/api/v1/health/ready', () =>
        HttpResponse.json({ status: 'ready', dependencies: [] }),
      ),
    );

    renderWithQueryClient(<HomeRoute />);

    expect(screen.getByRole('heading', { name: 'FinBot' })).toBeInTheDocument();
  });
});
