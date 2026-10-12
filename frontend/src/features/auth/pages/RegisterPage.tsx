// UC-01 Register Account. The confirmation message is the same whether or not
// the email already had an account (A1.3): either way an email is on its way.
import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { Link } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { SubmitButton } from '../../../shared/components/SubmitButton';
import { TextField } from '../../../shared/components/TextField';
import { applyFieldProblems, hasFieldErrors, onSubmitOf } from '../../../shared/lib/forms';
import { describeError } from '../../../shared/lib/problemMessages';
import { register } from '../api/authApi';
import { AuthPage } from '../components/AuthPage';
import {
  MIN_PASSWORD_LENGTH,
  registrationSchema,
  toRegistrationRequest,
  type RegistrationValues,
} from '../formSchemas';

const SERVER_FIELDS = ['full_name', 'email', 'password', 'role'] as const;

export function RegisterPage() {
  const form = useForm<RegistrationValues>({
    resolver: zodResolver(registrationSchema),
    defaultValues: {
      full_name: '',
      email: '',
      password: '',
      confirmPassword: '',
      role: 'CITIZEN',
    },
  });
  const { errors } = form.formState;
  const mutation = useMutation({
    mutationFn: (values: RegistrationValues) => register(toRegistrationRequest(values)),
    onError: (error) => {
      applyFieldProblems(error, SERVER_FIELDS, form.setError);
    },
  });

  if (mutation.isSuccess) {
    return (
      <AuthPage title="Check your email">
        <FormAlert tone="success">
          {`We have sent a message to ${mutation.variables.email}. Follow the link in it to confirm your address, then sign in.`}
        </FormAlert>
        <Link to="/login" className="underline">
          Go to sign in
        </Link>
      </AuthPage>
    );
  }

  return (
    <AuthPage title="Create your FinBot account">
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
          error={errors.email?.message}
          {...form.register('email')}
        />
        <TextField
          label="Password"
          type="password"
          autoComplete="new-password"
          hint={`At least ${String(MIN_PASSWORD_LENGTH)} characters. A memorable phrase works well.`}
          error={errors.password?.message}
          {...form.register('password')}
        />
        <TextField
          label="Confirm password"
          type="password"
          autoComplete="new-password"
          error={errors.confirmPassword?.message}
          {...form.register('confirmPassword')}
        />
        <fieldset className="space-y-2">
          <legend className="font-medium">I am registering as</legend>
          <label className="flex items-center gap-2">
            <input type="radio" value="CITIZEN" {...form.register('role')} />
            An individual taxpayer
          </label>
          <label className="flex items-center gap-2">
            <input type="radio" value="TAX_PROFESSIONAL" {...form.register('role')} />A tax
            professional
          </label>
        </fieldset>
        {mutation.isError && !hasFieldErrors(errors) && (
          <FormAlert tone="error">{describeError(mutation.error)}</FormAlert>
        )}
        <SubmitButton
          isPending={mutation.isPending}
          label="Create account"
          pendingLabel="Creating account…"
        />
      </form>
      <p>
        Already registered?{' '}
        <Link to="/login" className="underline">
          Sign in
        </Link>
      </p>
    </AuthPage>
  );
}
