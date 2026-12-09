import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { setupServer } from 'msw/node';
import { afterAll, afterEach, beforeAll } from 'vitest';

import { sessionStore } from '../shared/session/sessionStore';

export const server = setupServer();

Element.prototype.scrollIntoView = () => undefined;
if (typeof window.matchMedia !== 'function') {
  window.matchMedia = (query: string) =>
    ({
      matches: false,
      media: query,
      onchange: null,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      addListener: () => undefined,
      removeListener: () => undefined,
      dispatchEvent: () => false,
    }) as MediaQueryList;
}

if (typeof URL.createObjectURL !== 'function') {
  URL.createObjectURL = () => 'blob:finbot-test';
  URL.revokeObjectURL = () => undefined;
}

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
