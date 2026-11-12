// Vitest setup: DOM matchers and a Mock Service Worker server, so component
// tests exercise the real apiClient against mocked HTTP rather than mocked modules.
import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { setupServer } from 'msw/node';
import { afterAll, afterEach, beforeAll } from 'vitest';

import { sessionStore } from '../shared/session/sessionStore';

export const server = setupServer();

// jsdom does not lay out or scroll; the chat's follow-the-newest scroll is a no-op here.
Element.prototype.scrollIntoView = () => undefined;
// jsdom has no media queries; the theme falls back to light.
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

// jsdom has no object URLs; page previews only need a URL-shaped string.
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
