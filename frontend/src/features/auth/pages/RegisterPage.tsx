// UC-01 Register Account. The confirmation message is the same whether or not
// the email already had an account (A1.3): either way an email is on its way.
import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation } from '@tanstack/react-query';
import { useForm, useWatch } from 'react-hook-form';
import { Briefcase, MailCheck, User } from 'lucide-react';
import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import {
  HUMAN_CHECK_ON,
  HumanCheck,
  NEED_HUMAN,
  type HumanCheckHandle,
} from '../../../shared/components/HumanCheck';
import { SubmitButton } from '../../../shared/components/SubmitButton';
import { TextField } from '../../../shared/components/TextField';
import { applyFieldProblems, hasFieldErrors, onSubmitOf } from '../../../shared/lib/forms';
import { describeError } from '../../../shared/lib/problemMessages';
import { register } from '../api/authApi';
import { PasswordStrength } from '../../../shared/password/PasswordStrength';
import { AuthPage } from '../components/AuthPage';
import { registrationSchema, toRegistrationRequest, type RegistrationValues } from '../formSchemas';

const ROLES = [
  { value: 'CITIZEN', icon: User, title: 'An individual taxpayer', body: 'I file my own taxes' },
  {
    value: 'TAX_PROFESSIONAL',
    icon: Briefcase,
    title: 'A tax professional',
    body: 'I advise clients',
  },
] as const;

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
  const [password, fullName, email] = useWatch({
    control: form.control,
    name: ['password', 'full_name', 'email'],
  });
  const [captcha, setCaptcha] = useState<string | null>(null);
  const [captchaError, setCaptchaError] = useState<string | undefined>(undefined);
  const robot = useRef<HumanCheckHandle>(null);
  const mutation = useMutation({
    mutationFn: (values: RegistrationValues) =>
      register({
        ...toRegistrationRequest(values),
        ...(captcha === null ? {} : { captcha_token: captcha }),
      }),
    onError: (error) => {
      robot.current?.reset();
      applyFieldProblems(error, SERVER_FIELDS, form.setError);
    },
  });

  if (mutation.isSuccess) {
    return (
      <AuthPage title="Check your email" subtitle="One more step and you are in.">
        <MailCheck size={40} aria-hidden className="text-ok" />
        <FormAlert tone="success">
          {`We have sent a message to ${mutation.variables.email}. Follow the link in it to confirm your address, then sign in.`}
        </FormAlert>
        <Link
          to="/login"
          className="inline-flex w-full items-center justify-center rounded-xl bg-[#0a0a0a] px-5 py-2.5 font-medium text-white"
        >
          Go to sign in
        </Link>
      </AuthPage>
    );
  }

  return (
    <AuthPage title="Create your account" subtitle="Free, private, and ready in a minute.">
      <form
        noValidate
        className="space-y-4"
        onSubmit={onSubmitOf(
          form.handleSubmit((values) => {
            if (HUMAN_CHECK_ON && captcha === null) {
              setCaptchaError(NEED_HUMAN);
              return;
            }
            mutation.mutate(values);
          }),
        )}
      >
        <TextField
          label="Full name"
          autoComplete="name"
          placeholder="Areeb Khokhar"
          error={errors.full_name?.message}
          {...form.register('full_name')}
        />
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
          autoComplete="new-password"
          hint="Use 8 or more characters. Any letters, numbers, symbols or spaces work; longer is stronger."
          error={errors.password?.message}
          {...form.register('password')}
        />
        <PasswordStrength password={password} userInputs={[fullName, email]} />
        <TextField
          label="Confirm password"
          type="password"
          autoComplete="new-password"
          error={errors.confirmPassword?.message}
          {...form.register('confirmPassword')}
        />
        <fieldset className="space-y-2">
          <legend className="mb-1.5 text-sm font-medium">I am registering as</legend>
          <div className="grid grid-cols-2 gap-2">
            {ROLES.map(({ value, icon: Icon, title, body }) => (
              <label
                key={value}
                className="border-line bg-solid has-checked:border-ink has-checked:ring-ink/10 has-focus-visible:ring-ink/20 flex cursor-pointer flex-col gap-1 rounded-xl border p-3 transition-all has-checked:ring-4"
              >
                <input
                  type="radio"
                  value={value}
                  aria-label={title}
                  className="sr-only"
                  {...form.register('role')}
                />
                <Icon size={18} aria-hidden />
                <span className="text-sm font-medium">{title}</span>
                <span className="text-muted text-xs">{body}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <HumanCheck
          ref={robot}
          error={captchaError}
          onToken={(token) => {
            setCaptcha(token);
            if (token !== null) setCaptchaError(undefined);
          }}
        />
        {mutation.isError && !hasFieldErrors(errors) && (
          <FormAlert tone="error">{describeError(mutation.error, { inline: true })}</FormAlert>
        )}
        <SubmitButton
          block
          isPending={mutation.isPending}
          label="Create account"
          pendingLabel="Creating account…"
        />
      </form>
      <p className="text-faint text-center text-xs">
        By creating an account you agree to the{' '}
        <Link to="/terms" className="underline underline-offset-2">
          Terms of use
        </Link>{' '}
        and{' '}
        <Link to="/privacy" className="underline underline-offset-2">
          Privacy policy
        </Link>
        .
      </p>
      <p className="text-muted text-center text-sm">
        Already have an account?{' '}
        <Link to="/login" className="text-ink font-medium underline-offset-4 hover:underline">
          Sign in
        </Link>
      </p>
    </AuthPage>
  );
}
