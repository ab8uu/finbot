// UC-03 A3: name and email. Only changed fields are sent, and a new email
// address must be confirmed again before it counts as verified.
import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useForm, useWatch } from 'react-hook-form';

import { FormAlert } from '../../../shared/components/FormAlert';
import { SubmitButton } from '../../../shared/components/SubmitButton';
import { TextField } from '../../../shared/components/TextField';
import { applyFieldProblems, hasFieldErrors, onSubmitOf } from '../../../shared/lib/forms';
import { describeError } from '../../../shared/lib/problemMessages';
import { PROFILE_QUERY_KEY } from '../../../shared/lib/queryKeys';
import type { Account } from '../../../shared/session/sessionStore';
import { updateProfile, type ProfileUpdateRequest } from '../api/profileApi';
import { accountDetailsSchema, type AccountDetailsValues } from '../formSchemas';

const SERVER_FIELDS = ['full_name', 'email', 'current_password'] as const;

function changesFrom(account: Account, values: AccountDetailsValues): ProfileUpdateRequest {
  const request: ProfileUpdateRequest = {};
  if (values.full_name !== account.full_name) {
    request.full_name = values.full_name;
  }
  if (values.email.trim().toLowerCase() !== account.email) {
    request.email = values.email;
    request.current_password = values.current_password;
  }
  return request;
}

export function AccountDetailsForm({ account }: { account: Account }) {
  const queryClient = useQueryClient();
  const form = useForm<AccountDetailsValues>({
    resolver: zodResolver(accountDetailsSchema(account.email)),
    defaultValues: { full_name: account.full_name, email: account.email, current_password: '' },
  });
  const { errors } = form.formState;
  const email = useWatch({ control: form.control, name: 'email' });
  const emailChanged = email.trim().toLowerCase() !== account.email;
  const mutation = useMutation({
    mutationFn: (values: AccountDetailsValues) => updateProfile(changesFrom(account, values)),
    onSuccess: (updated) => {
      queryClient.setQueryData(PROFILE_QUERY_KEY, updated);
      form.reset({ full_name: updated.full_name, email: updated.email, current_password: '' });
    },
    onError: (error) => {
      applyFieldProblems(error, SERVER_FIELDS, form.setError);
    },
  });

  return (
    <section
      aria-labelledby="details-heading"
      id="account"
      className="card-light bg-solid/90 border-line scroll-mt-6 space-y-5 rounded-2xl border p-6 backdrop-blur"
    >
      <header>
        <h2 id="details-heading" className="font-display text-lg font-semibold tracking-tight">
          Your details
        </h2>
        <p className="text-muted mt-0.5 text-sm">
          How you appear in FinBot, and where we email you.
        </p>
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
          label="Full name"
          autoComplete="name"
          error={errors.full_name?.message}
          {...form.register('full_name')}
        />
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          hint={emailChanged ? 'We will send a confirmation link to the new address.' : undefined}
          error={errors.email?.message}
          {...form.register('email')}
        />
        {emailChanged && (
          <TextField
            label="Current password"
            type="password"
            autoComplete="current-password"
            error={errors.current_password?.message}
            {...form.register('current_password')}
          />
        )}
        {mutation.isSuccess && <FormAlert tone="success">Your details have been saved.</FormAlert>}
        {mutation.isError && !hasFieldErrors(errors) && (
          <FormAlert tone="error">{describeError(mutation.error)}</FormAlert>
        )}
        <SubmitButton isPending={mutation.isPending} label="Save details" pendingLabel="Saving…" />
      </form>
    </section>
  );
}
