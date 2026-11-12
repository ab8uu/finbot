// Frame for every page: restores the session once per load (from the httpOnly
// refresh cookie). A signed-in user's navigation is the chat shell's sidebar;
// a visitor gets a slim public header.
import { Link, Outlet, useLocation } from 'react-router-dom';

import { Logo } from '../shared/components/Logo';
import { useRestoreSession, useSession } from '../shared/session/useSession';

// Pages that bring their own navigation: the landing page and the sign-in frame.
const OWN_FRAME = [
  '/',
  '/login',
  '/register',
  '/forgot-password',
  '/reset-password',
  '/verify-email',
  '/status',
];

export function AppLayout() {
  const { isRestoring } = useRestoreSession();
  const { account } = useSession();
  const { pathname } = useLocation();

  // Signed in, the chat shell is the frame; a visitor gets the public header.
  if (isRestoring) {
    return (
      <p role="status" className="text-muted p-8">
        Loading…
      </p>
    );
  }
  if (account !== null || OWN_FRAME.includes(pathname)) {
    return <Outlet />;
  }
  return (
    <>
      <header className="glass border-line sticky top-0 z-20 border-b">
        <nav aria-label="Main" className="mx-auto flex max-w-5xl items-center gap-6 px-6 py-3">
          <Link to="/" className="flex items-center gap-2">
            <Logo size={26} className="text-lg" />
          </Link>
          <span className="flex-1" />
          <Link to="/login" className="text-muted hover:text-ink text-sm">
            Sign in
          </Link>
          <Link
            to="/register"
            className="brand-gradient rounded-full px-4 py-1.5 text-sm font-medium text-white"
          >
            Create account
          </Link>
        </nav>
      </header>
      <Outlet />
    </>
  );
}
