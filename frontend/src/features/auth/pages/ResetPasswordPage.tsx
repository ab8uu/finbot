// UC-02 A1.2, second half: choose a new password with the emailed token.
// Every existing session ends on the server, so the user signs in afresh.
import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { useForm, useWatch } from 'react-hook-form';
import { Link, useLocation, useNavigate } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { SubmitButton } from '../../../shared/components/SubmitButton';
import { TextField } from '../../../shared/components/TextField';
import { PasswordStrength } from '../../../shared/password/PasswordStrength';
import { applyFieldProblems, hasFieldErrors, onSubmitOf } from '../../../shared/lib/forms';
import { readLinkToken } from '../../../shared/lib/linkToken';
import { describeError } from '../../../shared/lib/problemMessages';
import { confirmPasswordReset } from '../api/authApi';
import { AuthPage } from '../components/AuthPage';
import { newPasswordSchema, type NewPasswordValues } from '../formSchemas';

const SERVER_FIELDS = ['new_password'] as const;

export function ResetPasswordPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const [token] = useState(() => readLinkToken(location.hash));
  const form = useForm<NewPasswordValues>({
    resolver: zodResolver(newPasswordSchema),
    defaultValues: { new_password: '', confirmPassword: '' },
  });
  const { errors } = form.formState;
  const newPassword = useWatch({ control: form.control, name: 'new_password' });
  const mutation = useMutation({
    mutationFn: (values: NewPasswordValues) =>
      confirmPasswordReset({ token: token ?? '', new_password: values.new_password }),
    onError: (error) => {
      applyFieldProblems(error, SERVER_FIELDS, form.setError);
    },
  });

  useEffect(() => {
    // Keep the single-use token out of the address bar and browser history.
    if (location.hash !== '') {
      void navigate({ pathname: location.pathname, hash: '' }, { replace: true });
    }
  }, [location.hash, location.pathname, navigate]);

  if (token === null) {
    return (
      <AuthPage title="Reset your password">
        <FormAlert tone="error">
          This reset link is incomplete. Open the link from your email again.
        </FormAlert>
        <Link
          to="/forgot-password"
          className="text-ink text-sm font-medium underline underline-offset-4"
        >
          Request a new link
        </Link>
      </AuthPage>
    );
  }
  if (mutation.isSuccess) {
    return (
      <AuthPage title="Password changed">
        <FormAlert tone="success">
          Your password has been changed and every device has been signed out.
        </FormAlert>
        <Link to="/login" className="text-ink text-sm font-medium underline underline-offset-4">
          Sign in with your new password
        </Link>
      </AuthPage>
    );
  }

  return (
    <AuthPage title="Choose a new password">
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
          label="New password"
          type="password"
          autoComplete="new-password"
          hint="Use 8 or more characters. Any letters, numbers, symbols or spaces work; longer is stronger."
          error={errors.new_password?.message}
          {...form.register('new_password')}
        />
        <PasswordStrength password={newPassword} />
        <TextField
          label="Confirm new password"
          type="password"
          autoComplete="new-password"
          error={errors.confirmPassword?.message}
          {...form.register('confirmPassword')}
        />
        {mutation.isError && !hasFieldErrors(errors) && (
          <FormAlert tone="error">{describeError(mutation.error)}</FormAlert>
        )}
        <SubmitButton
          block
          isPending={mutation.isPending}
          label="Change password"
          pendingLabel="Changing…"
        />
      </form>
      {mutation.isError && (
        <Link
          to="/forgot-password"
          className="text-ink text-sm font-medium underline underline-offset-4"
        >
          Request a new link
        </Link>
      )}
    </AuthPage>
  );
}
