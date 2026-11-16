// UC-02 Log In. Every failure reads the same (E1.3), so the page never hints
// whether the email exists or the account is locked.
import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { Link, useLocation, useNavigate } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { SubmitButton } from '../../../shared/components/SubmitButton';
import { TextField } from '../../../shared/components/TextField';
import { onSubmitOf } from '../../../shared/lib/forms';
import { describeError } from '../../../shared/lib/problemMessages';
import { logIn } from '../../../shared/session/sessionApi';
import { AuthPage } from '../components/AuthPage';
import { loginSchema, type LoginValues } from '../formSchemas';

const DEFAULT_DESTINATION = '/';
// Administrators use the admin dashboard only; it has no chat.
const ADMIN_HOME = '/admin';

/** Where a guarded route sent the user from, so sign-in can return them there. */
function destinationFrom(state: unknown): string {
  if (typeof state === 'object' && state !== null && 'from' in state) {
    const { from } = state;
    if (typeof from === 'string' && from.startsWith('/')) {
      return from;
    }
  }
  return DEFAULT_DESTINATION;
}

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const form = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  });
  const { errors } = form.formState;
  const mutation = useMutation({
    mutationFn: logIn,
    onSuccess: (account) => {
      const destination = destinationFrom(location.state);
      const home =
        account.role === 'PLATFORM_ADMIN'
          ? destination.startsWith(ADMIN_HOME)
            ? destination
            : ADMIN_HOME
          : destination;
      void navigate(home, { replace: true });
    },
  });

  return (
    <AuthPage title="Welcome back" subtitle="Sign in to continue to FinBot.">
      <form
        noValidate
        className="space-y-4"
        onSubmit={onSubmitOf(
          form.handleSubmit((values) => {
            mutation.mutate(values);
          }),
        )}
      >
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          error={errors.email?.message}
          {...form.register('email')}
        />
        <TextField
          label="Password"
          type="password"
          autoComplete="current-password"
          aside={
            <Link to="/forgot-password" className="text-link text-xs font-medium hover:underline">
              Forgot password?
            </Link>
          }
          error={errors.password?.message}
          {...form.register('password')}
        />
        {mutation.isError && <FormAlert tone="error">{describeError(mutation.error)}</FormAlert>}
        <SubmitButton
          block
          isPending={mutation.isPending}
          label="Sign in"
          pendingLabel="Signing in…"
        />
      </form>
      <p className="text-muted text-center text-sm">
        New to FinBot?{' '}
        <Link to="/register" className="text-ink font-medium underline-offset-4 hover:underline">
          Create an account
        </Link>
      </p>
    </AuthPage>
  );
}
