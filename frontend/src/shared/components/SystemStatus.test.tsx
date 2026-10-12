import { screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';

import { server } from '../../test/setup';
import { renderWithQueryClient } from '../../test/renderWithQueryClient';
import { SystemStatus } from './SystemStatus';

const READY_URL = '/api/v1/health/ready';

function readiness(status: 'ready' | 'not_ready', down: string[] = []) {
  return {
    status,
    dependencies: ['postgres', 'redis'].map((name) => ({
      name,
      status: down.includes(name) ? 'down' : 'up',
      latency_ms: 1.5,
      detail: down.includes(name) ? 'unreachable' : null,
    })),
  };
}

describe('SystemStatus', () => {
  it('shows a loading state before the API answers', () => {
    server.use(http.get(READY_URL, () => new Promise(() => undefined)));

    renderWithQueryClient(<SystemStatus />);

    expect(screen.getByRole('status')).toHaveTextContent('Checking FinBot services');
  });

  it('reports all services ready when every store is up', async () => {
    server.use(http.get(READY_URL, () => HttpResponse.json(readiness('ready'))));

    renderWithQueryClient(<SystemStatus />);

    expect(await screen.findByText('All FinBot services are ready.')).toBeInTheDocument();
  });

  it('names the store that is down when readiness answers 503', async () => {
    server.use(
      http.get(READY_URL, () =>
        HttpResponse.json(readiness('not_ready', ['redis']), { status: 503 }),
      ),
    );

    renderWithQueryClient(<SystemStatus />);

    expect(await screen.findByText('down (unreachable)')).toBeInTheDocument();
  });

  it('shows an alert when the API cannot be reached', async () => {
    server.use(http.get(READY_URL, () => HttpResponse.error()));

    renderWithQueryClient(<SystemStatus />);

    expect(await screen.findByRole('alert')).toHaveTextContent('FinBot API is unreachable');
  });

  it('handles a readiness answer with no dependencies', async () => {
    server.use(http.get(READY_URL, () => HttpResponse.json({ status: 'ready', dependencies: [] })));

    renderWithQueryClient(<SystemStatus />);

    expect(await screen.findByText(/No backing services are configured/)).toBeInTheDocument();
  });
});
