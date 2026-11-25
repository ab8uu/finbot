// FinBot's loading states, one look everywhere:
// - ``PageLoader``: the whole screen, while the app starts or a page's code loads;
// - ``Loading``: inside a page, while its data arrives (a spinner and a sentence);
// - ``RouteProgress``: a thin bar along the top while the next page is fetched.
import type { ReactNode } from 'react';
import { useNavigation } from 'react-router-dom';

import { LogoMark } from './Logo';

export function PageLoader({ label = 'Loading FinBot…' }: { label?: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="bg-paper flex min-h-dvh flex-col items-center justify-center gap-5"
    >
      <div className="relative">
        <span aria-hidden className="loader-halo absolute -inset-4 rounded-3xl" />
        <LogoMark size={56} thinking />
      </div>
      <p className="shimmer-text text-sm">{label}</p>
      <span aria-hidden className="loader-track">
        <span className="loader-track-fill" />
      </span>
    </div>
  );
}

export function Loading({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <p role="status" className={`text-muted flex items-center gap-2.5 py-6 ${className}`}>
      <span aria-hidden className="loader-spinner" />
      <span className="shimmer-text">{children}</span>
    </p>
  );
}

/** Shown while a lazily loaded page (or its data) is on its way. */
export function RouteProgress() {
  const navigation = useNavigation();
  if (navigation.state === 'idle') return null;
  return (
    <div
      role="progressbar"
      aria-label="Loading the page"
      className="pointer-events-none fixed inset-x-0 top-0 z-[100] h-0.5 overflow-hidden"
    >
      <span className="route-progress-bar block h-full" />
    </div>
  );
}
