// What a visitor sees on an address that does not exist, or if a page fails
// to draw: a plain explanation and a way back, never a blank screen.
import { Compass, RotateCcw } from 'lucide-react';
import { isRouteErrorResponse, Link, useRouteError } from 'react-router-dom';

import { Aurora } from '../shared/components/Aurora';
import { Logo } from '../shared/components/Logo';

function Frame({ title, body, retry }: { title: string; body: string; retry: boolean }) {
  return (
    <div className="relative flex min-h-dvh flex-col">
      <Aurora />
      <header className="relative px-6 py-5">
        <Link to="/" aria-label="FinBot home">
          <Logo size={28} className="text-lg" />
        </Link>
      </header>
      <main className="relative mx-auto my-auto max-w-lg px-6 py-16 text-center">
        <Compass size={36} aria-hidden className="text-muted mx-auto" />
        <h1 className="font-display mt-6 text-4xl font-semibold tracking-[-0.03em]">{title}</h1>
        <p className="text-muted mt-3 text-lg">{body}</p>
        <div className="mt-8 flex justify-center gap-3">
          <Link
            to="/"
            className="rounded-xl bg-[#0a0a0a] px-5 py-2.5 font-medium text-white transition-transform hover:-translate-y-px"
          >
            Go to FinBot
          </Link>
          {retry && (
            <button
              type="button"
              onClick={() => {
                window.location.reload();
              }}
              className="border-line bg-solid inline-flex items-center gap-2 rounded-xl border px-5 py-2.5 font-medium"
            >
              <RotateCcw size={16} aria-hidden /> Try again
            </button>
          )}
        </div>
      </main>
    </div>
  );
}

export function NotFoundPage() {
  return (
    <Frame
      title="Page not found"
      body="That address does not lead anywhere in FinBot. It may have moved, or the link may be incomplete."
      retry={false}
    />
  );
}

/** The router's error element: a missing page, or an unexpected failure while drawing one. */
export function ErrorPage() {
  const error = useRouteError();
  if (isRouteErrorResponse(error) && error.status === 404) {
    return <NotFoundPage />;
  }
  return (
    <Frame
      title="Something went wrong"
      body="FinBot could not show this page. Your data is safe; reloading usually fixes it."
      retry
    />
  );
}
