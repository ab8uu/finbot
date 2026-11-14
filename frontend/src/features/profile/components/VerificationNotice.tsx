// UC-02 A3.3: an unconfirmed account is told what it cannot do yet and can ask
// for a new confirmation link.
import { useMutation } from '@tanstack/react-query';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { resendVerificationEmail } from '../api/profileApi';

export function VerificationNotice({ email }: { email: string }) {
  const mutation = useMutation({ mutationFn: resendVerificationEmail });

  return (
    <section
      aria-label="Email confirmation"
      className="border-warn/30 bg-warn-soft space-y-3 rounded-2xl border p-5 text-sm"
    >
      <p>
        Your email address <strong>{email}</strong> is not confirmed yet. Until it is, you cannot
        give consent to process your financial documents.
      </p>
      {mutation.isSuccess ? (
        <FormAlert tone="success">{`A new confirmation link is on its way to ${email}.`}</FormAlert>
      ) : (
        <button
          type="button"
          disabled={mutation.isPending}
          onClick={() => {
            mutation.mutate();
          }}
          className="rounded-lg bg-[#0a0a0a] px-3.5 py-1.5 font-medium text-white disabled:opacity-60"
        >
          {mutation.isPending ? 'Sending…' : 'Send a new confirmation link'}
        </button>
      )}
      {mutation.isError && <FormAlert tone="error">{describeError(mutation.error)}</FormAlert>}
    </section>
  );
}
