import { screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';

import { server } from '../test/setup';
import { renderWithQueryClient } from '../test/renderWithQueryClient';
import { HomeRoute } from './HomeRoute';

describe('HomeRoute', () => {
  it('renders the landing page', () => {
    server.use(
      http.get('/api/v1/health/ready', () =>
        HttpResponse.json({ status: 'ready', dependencies: [] }),
      ),
    );

    renderWithQueryClient(
      <MemoryRouter>
        <HomeRoute />
      </MemoryRouter>,
    );

    expect(
      screen.getByRole('heading', { level: 1, name: /checked against the law/ }),
    ).toBeInTheDocument();
  });
});
