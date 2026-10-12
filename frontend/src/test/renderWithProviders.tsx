import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, type RenderResult } from '@testing-library/react';
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router-dom';

interface RenderOptions {
  /** Where the browser starts, e.g. ``/verify-email#token=abc``. */
  at?: string;
  /** Extra routes, so a test can see where a page navigates to. */
  routes?: RouteObject[];
}

/** Render a routed page with a fresh query client and an in-memory router. */
export function renderAtRoute(
  path: string,
  element: React.ReactElement,
  { at = path, routes = [] }: RenderOptions = {},
): RenderResult & { router: ReturnType<typeof createMemoryRouter> } {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const router = createMemoryRouter([{ path, element }, ...routes], { initialEntries: [at] });
  const result = render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { ...result, router };
}
