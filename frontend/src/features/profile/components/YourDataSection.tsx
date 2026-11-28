// Your data: take a copy of everything FinBot holds, or delete the account for
// good. Deleting asks for the password and an explicit "I understand", because
// it cannot be undone; administrators are removed by another administrator.
import { useMutation } from '@tanstack/react-query';
import { Download, Trash2 } from 'lucide-react';
import { useId, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { TextField } from '../../../shared/components/TextField';
import { ApiError } from '../../../shared/lib/http';
import { describeError } from '../../../shared/lib/problemMessages';
import type { Account } from '../../../shared/session/sessionStore';
import { deleteAccount, downloadMyData } from '../api/profileApi';

const WHAT_GOES = [
  'Your chats, questions and calculations',
  'Your uploaded documents and their files',
  'Your imported bank transactions and reconciliation findings',
  'Your name and email address',
] as const;

function DeleteAccount() {
  const navigate = useNavigate();
  const headingId = useId();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState('');
  const [understood, setUnderstood] = useState(false);
  const removal = useMutation({
    mutationFn: () => deleteAccount(password),
    onSuccess: () => {
      void navigate('/', { replace: true });
    },
  });
  const wrongPassword =
    removal.error instanceof ApiError &&
    removal.error.fieldProblems.some((problem) => problem.field === 'current_password');

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => {
          setOpen(true);
        }}
        className="border-danger/40 text-danger hover:bg-danger-soft inline-flex items-center gap-2 rounded-xl border px-4 py-2 text-sm font-medium transition-colors"
      >
        <Trash2 size={15} aria-hidden /> Delete my account
      </button>
    );
  }
  return (
    <form
      aria-labelledby={headingId}
      noValidate
      className="border-danger/30 bg-danger-soft space-y-4 rounded-xl border p-5"
      onSubmit={(event) => {
        event.preventDefault();
        removal.mutate();
      }}
    >
      <h3 id={headingId} className="text-lg font-semibold">
        Delete your account?
      </h3>
      <div className="text-sm">
        <p>This removes, permanently:</p>
        <ul className="mt-1 list-disc space-y-1 pl-5">
          {WHAT_GOES.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
        <p className="text-muted mt-2">
          It cannot be undone. Download your data first if you want a copy.
        </p>
      </div>
      <TextField
        label="Your password"
        type="password"
        autoComplete="current-password"
        value={password}
        error={wrongPassword ? 'That password is not right.' : undefined}
        onChange={(event) => {
          setPassword(event.target.value);
        }}
      />
      <label className="flex items-start gap-2 text-sm">
        <input
          type="checkbox"
          className="mt-0.5"
          checked={understood}
          onChange={(event) => {
            setUnderstood(event.target.checked);
          }}
        />
        I understand my account and everything in it will be deleted.
      </label>
      {removal.isError && !wrongPassword && (
        <FormAlert tone="error">{describeError(removal.error)}</FormAlert>
      )}
      <div className="flex flex-wrap gap-3">
        <button
          type="submit"
          disabled={!understood || password === '' || removal.isPending}
          className="bg-danger rounded-xl px-4 py-2 font-medium text-white disabled:opacity-50"
        >
          {removal.isPending ? 'Deleting…' : 'Delete permanently'}
        </button>
        <button
          type="button"
          onClick={() => {
            setOpen(false);
            setPassword('');
            setUnderstood(false);
            removal.reset();
          }}
          className="border-line bg-solid rounded-xl border px-4 py-2 font-medium"
        >
          Keep my account
        </button>
      </div>
    </form>
  );
}

export function YourDataSection({ account }: { account: Account }) {
  const download = useMutation({ mutationFn: downloadMyData });
  const isAdmin = account.role === 'PLATFORM_ADMIN';

  return (
    <section
      aria-labelledby="data-heading"
      id="data"
      className="card-light bg-solid/90 border-line scroll-mt-6 space-y-6 rounded-2xl border p-6 backdrop-blur"
    >
      <header>
        <h2 id="data-heading" className="font-display text-lg font-semibold tracking-tight">
          Your data
        </h2>
        <p className="text-muted mt-0.5 text-sm">
          It is yours: take a copy whenever you like, or remove it for good.
        </p>
      </header>
      <div className="space-y-3">
        <h3 className="font-medium">Download a copy</h3>
        <p className="text-muted text-sm">
          One file with your account details, chats, questions and answers, documents and
          calculations. Identity numbers stay masked, as they are everywhere in FinBot.
        </p>
        {download.isError && <FormAlert tone="error">{describeError(download.error)}</FormAlert>}
        <button
          type="button"
          disabled={download.isPending}
          onClick={() => {
            download.mutate();
          }}
          className="bg-ink text-paper inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition-transform hover:-translate-y-px disabled:opacity-60"
        >
          <Download size={15} aria-hidden />
          {download.isPending ? 'Preparing…' : 'Download my data'}
        </button>
      </div>
      <div className="border-line space-y-3 border-t pt-6">
        <h3 className="text-danger font-medium">Delete account</h3>
        {isAdmin ? (
          <p className="text-muted text-sm">
            Administrator accounts can only be removed by another administrator, so FinBot is never
            left without one.
          </p>
        ) : (
          <DeleteAccount />
        )}
      </div>
    </section>
  );
}
