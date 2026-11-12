// UC-02 A1.2, first half: ask for a reset link. The confirmation is worded so
// it is true whether or not the address has an account.
import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { Link } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { SubmitButton } from '../../../shared/components/SubmitButton';
import { TextField } from '../../../shared/components/TextField';
import { onSubmitOf } from '../../../shared/lib/forms';
import { describeError } from '../../../shared/lib/problemMessages';
import { requestPasswordReset } from '../api/authApi';
import { AuthPage } from '../components/AuthPage';
import { resetRequestSchema, type ResetRequestValues } from '../formSchemas';

export function ForgotPasswordPage() {
  const form = useForm<ResetRequestValues>({
    resolver: zodResolver(resetRequestSchema),
    defaultValues: { email: '' },
  });
  const mutation = useMutation({
    mutationFn: (values: ResetRequestValues) => requestPasswordReset(values.email),
  });

  if (mutation.isSuccess) {
    return (
      <AuthPage title="Check your email">
        <FormAlert tone="success">
          If an account uses that address, we have sent it a link to choose a new password. The link
          expires in 30 minutes.
        </FormAlert>
        <Link to="/login" className="text-ink text-sm font-medium underline underline-offset-4">
          Back to sign in
        </Link>
      </AuthPage>
    );
  }

  return (
    <AuthPage title="Reset your password">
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
          error={form.formState.errors.email?.message}
          {...form.register('email')}
        />
        {mutation.isError && <FormAlert tone="error">{describeError(mutation.error)}</FormAlert>}
        <SubmitButton
          block
          isPending={mutation.isPending}
          label="Send reset link"
          pendingLabel="Sending…"
        />
      </form>
    </AuthPage>
  );
}
