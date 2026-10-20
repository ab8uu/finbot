// Frame for every page: restores the session once per load (from the httpOnly
// refresh cookie), then shows navigation that matches whether anyone is signed in.
import { useMutation } from '@tanstack/react-query';
import { Link, Outlet, useNavigate } from 'react-router-dom';

import { logOut } from '../shared/session/sessionApi';
import { useRestoreSession, useSession } from '../shared/session/useSession';

export function AppLayout() {
  const { isRestoring } = useRestoreSession();
  const { account } = useSession();
  const navigate = useNavigate();
  const signOut = useMutation({
    mutationFn: logOut,
    onSettled: () => {
      void navigate('/login', { replace: true });
    },
  });

  return (
    <>
      <header className="border-b">
        <nav aria-label="Main" className="mx-auto flex max-w-4xl items-center gap-6 p-4">
          <Link to="/" className="text-lg font-bold">
            FinBot
          </Link>
          <span className="flex-1" />
          {!isRestoring &&
            (account === null ? (
              <>
                <Link to="/login">Sign in</Link>
                <Link to="/register">Create account</Link>
              </>
            ) : (
              <>
                <Link to="/documents">Documents</Link>
                <Link to="/transactions">Transactions</Link>
                <Link to="/reconciliation">Reconciliation</Link>
                <Link to="/ask">Ask</Link>
                <Link to="/calculate">Calculate</Link>
                <Link to="/profile">{account.full_name}</Link>
                <button
                  type="button"
                  disabled={signOut.isPending}
                  onClick={() => {
                    signOut.mutate();
                  }}
                >
                  Sign out
                </button>
              </>
            ))}
        </nav>
      </header>
      {isRestoring ? (
        <p role="status" className="p-8">
          Loading…
        </p>
      ) : (
        <Outlet />
      )}
    </>
  );
}
