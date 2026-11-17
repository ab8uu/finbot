// UC-03 A3.3: change the password while signed in. Other devices are signed
// out; this one carries on with the fresh session the server returns.
import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation } from '@tanstack/react-query';
import { useForm, useWatch } from 'react-hook-form';

import { FormAlert } from '../../../shared/components/FormAlert';
import { SubmitButton } from '../../../shared/components/SubmitButton';
import { TextField } from '../../../shared/components/TextField';
import { PasswordStrength } from '../../../shared/password/PasswordStrength';
import { applyFieldProblems, hasFieldErrors, onSubmitOf } from '../../../shared/lib/forms';
import { describeError } from '../../../shared/lib/problemMessages';
import { changePassword } from '../api/profileApi';
import { passwordChangeSchema, type PasswordChangeValues } from '../formSchemas';

const SERVER_FIELDS = ['current_password', 'new_password'] as const;
const EMPTY: PasswordChangeValues = { current_password: '', new_password: '', confirmPassword: '' };

export function PasswordChangeForm() {
  const form = useForm<PasswordChangeValues>({
    resolver: zodResolver(passwordChangeSchema),
    defaultValues: EMPTY,
  });
  const { errors } = form.formState;
  const newPassword = useWatch({ control: form.control, name: 'new_password' });
  const mutation = useMutation({
    mutationFn: ({ current_password, new_password }: PasswordChangeValues) =>
      changePassword({ current_password, new_password }),
    onSuccess: () => {
      form.reset(EMPTY);
    },
    onError: (error) => {
      applyFieldProblems(error, SERVER_FIELDS, form.setError);
    },
  });

  return (
    <section
      aria-labelledby="password-heading"
      id="security"
      className="card-light bg-solid/90 border-line scroll-mt-6 space-y-5 rounded-2xl border p-6 backdrop-blur"
    >
      <header>
        <h2 id="password-heading" className="font-display text-lg font-semibold tracking-tight">
          Password
        </h2>
        <p className="text-muted mt-0.5 text-sm">Changing it signs you out everywhere else.</p>
      </header>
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
          label="Current password"
          type="password"
          autoComplete="current-password"
          error={errors.current_password?.message}
          {...form.register('current_password')}
        />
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
        {mutation.isSuccess && (
          <FormAlert tone="success">
            Your password has been changed. Other devices have been signed out.
          </FormAlert>
        )}
        {mutation.isError && !hasFieldErrors(errors) && (
          <FormAlert tone="error">{describeError(mutation.error)}</FormAlert>
        )}
        <SubmitButton
          isPending={mutation.isPending}
          label="Change password"
          pendingLabel="Changing…"
        />
      </form>
    </section>
  );
}
