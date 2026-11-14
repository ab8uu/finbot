// UC-01: the page the confirmation email links to. The token is read from the
// URL fragment once, then removed from the address bar and history.
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { readLinkToken } from '../../../shared/lib/linkToken';
import { describeError } from '../../../shared/lib/problemMessages';
import { PROFILE_QUERY_KEY } from '../../../shared/lib/queryKeys';
import { useSession } from '../../../shared/session/useSession';
import { verifyEmail } from '../api/authApi';
import { AuthPage } from '../components/AuthPage';

export function VerifyEmailPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { account } = useSession();
  const [token] = useState(() => readLinkToken(location.hash));
  const submitted = useRef(false);
  const mutation = useMutation({
    mutationFn: verifyEmail,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: PROFILE_QUERY_KEY }),
  });
  const { mutate } = mutation;

  useEffect(() => {
    // The link works once, so React's development double-effect must not spend it twice.
    if (token === null || submitted.current) {
      return;
    }
    submitted.current = true;
    void navigate({ pathname: location.pathname, hash: '' }, { replace: true });
    mutate(token);
  }, [token, mutate, navigate, location.pathname]);

  const next =
    account === null
      ? { to: '/login', label: 'Sign in' }
      : { to: '/profile', label: 'Go to your profile' };

  if (token === null) {
    return (
      <AuthPage title="Confirm your email">
        <FormAlert tone="error">
          This confirmation link is incomplete. Open the link from your email again.
        </FormAlert>
      </AuthPage>
    );
  }
  if (mutation.isSuccess) {
    return (
      <AuthPage title="Email confirmed">
        <FormAlert tone="success">Your email address is confirmed.</FormAlert>
        <Link to={next.to} className="text-ink text-sm font-medium underline underline-offset-4">
          {next.label}
        </Link>
      </AuthPage>
    );
  }
  if (mutation.isError) {
    return (
      <AuthPage title="Confirm your email">
        <FormAlert tone="error">{describeError(mutation.error)}</FormAlert>
        <p>
          {account === null
            ? 'Sign in to send yourself a new confirmation link.'
            : 'You can send yourself a new confirmation link from your profile.'}
        </p>
        <Link to={next.to} className="text-ink text-sm font-medium underline underline-offset-4">
          {next.label}
        </Link>
      </AuthPage>
    );
  }
  return (
    <AuthPage title="Confirm your email">
      <p role="status">Confirming your email address…</p>
    </AuthPage>
  );
}
