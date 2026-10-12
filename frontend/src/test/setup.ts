// Vitest setup: DOM matchers and a Mock Service Worker server, so component
// tests exercise the real apiClient against mocked HTTP rather than mocked modules.
import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { setupServer } from 'msw/node';
import { afterAll, afterEach, beforeAll } from 'vitest';

import { sessionStore } from '../shared/session/sessionStore';

export const server = setupServer();

beforeAll(() => {
  server.listen({ onUnhandledFrame: 'error' });
});
afterEach(() => {
  server.resetHandlers();
  cleanup();
  sessionStore.clear();
});
afterAll(() => {
  server.close();
});
