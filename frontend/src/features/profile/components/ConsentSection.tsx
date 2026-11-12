// UC-03 A1.3 and A2.3: grant or withdraw consent to process financial
// documents. Withdrawal shows its consequences first and needs explicit
// confirmation (E2.3); the server refuses it otherwise.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useId, useState } from 'react';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { PROFILE_QUERY_KEY } from '../../../shared/lib/queryKeys';
import type { Account } from '../../../shared/session/sessionStore';
import {
  fetchWithdrawalImpact,
  grantConsent,
  withdrawConsent,
  type WithdrawalConsequence,
} from '../api/profileApi';

export const WITHDRAWAL_IMPACT_QUERY_KEY = ['profile', 'withdrawal-impact'] as const;

const CONSEQUENCE_TEXT: Record<WithdrawalConsequence, string> = {
  new_uploads_and_imports_blocked:
    'You will not be able to upload documents or import statements until you consent again.',
  queued_jobs_cancelled:
    'Document processing, imports and reconciliation runs that are queued or running will be cancelled.',
  documents_discarded: 'The documents you uploaded will be discarded.',
  transaction_records_deleted:
    'The transaction records you imported will be deleted; each import keeps only its file name and row counts.',
  finding_text_cleared:
    'Your reconciliation runs are kept, but every finding loses its explanation, evidence and your notes.',
  tax_question_text_cleared: 'The text of the tax questions you asked will be cleared.',
  audit_log_unchanged: 'The audit log of actions on your account is kept unchanged.',
  regrant_does_not_restore:
    'Consenting again later does not bring back anything removed by this withdrawal.',
};

function formatDate(isoTimestamp: string): string {
  return new Date(isoTimestamp).toLocaleDateString(undefined, { dateStyle: 'long' });
}

export function ConsentSection({ account }: { account: Account }) {
  const queryClient = useQueryClient();
  const [isWithdrawing, setIsWithdrawing] = useState(false);
  const saveAccount = (updated: Account) => {
    queryClient.setQueryData(PROFILE_QUERY_KEY, updated);
  };
  const grant = useMutation({ mutationFn: grantConsent, onSuccess: saveAccount });

  return (
    <section
      aria-labelledby="consent-heading"
      id="privacy"
      className="card-light bg-solid/90 border-line scroll-mt-6 space-y-5 rounded-2xl border p-6 backdrop-blur"
    >
      <header>
        <h2 id="consent-heading" className="font-display text-lg font-semibold tracking-tight">
          Consent to process your financial documents
        </h2>
        <p className="text-muted mt-0.5 text-sm">
          FinBot reads your documents only with your permission. You can change your mind at any
          time.
        </p>
      </header>
      {account.consent_granted_at === null ? (
        <>
          <p>
            FinBot needs your consent before it can read the documents and statements you upload.
          </p>
          {!account.email_verified && (
            <p className="text-warn text-sm">Confirm your email address before giving consent.</p>
          )}
          <button
            type="button"
            disabled={!account.email_verified || grant.isPending}
            onClick={() => {
              grant.mutate();
            }}
            className="rounded-xl bg-[#0a0a0a] px-5 py-2.5 font-medium text-white transition-transform hover:-translate-y-px disabled:opacity-60"
          >
            {grant.isPending ? 'Saving…' : 'Give consent'}
          </button>
          {grant.isError && <FormAlert tone="error">{describeError(grant.error)}</FormAlert>}
        </>
      ) : (
        <>
          <p
            role="status"
            className="bg-ok-soft text-ok inline-flex rounded-full px-3 py-1 text-sm font-medium"
          >{`You gave consent on ${formatDate(account.consent_granted_at)}.`}</p>
          {isWithdrawing ? (
            <WithdrawalConfirmation
              onDone={(updated) => {
                saveAccount(updated);
                setIsWithdrawing(false);
              }}
              onCancel={() => {
                setIsWithdrawing(false);
              }}
            />
          ) : (
            <button
              type="button"
              onClick={() => {
                setIsWithdrawing(true);
              }}
              className="border-danger/40 text-danger hover:bg-danger-soft rounded-xl border px-4 py-2 text-sm font-medium transition-colors"
            >
              Withdraw consent…
            </button>
          )}
        </>
      )}
    </section>
  );
}

interface WithdrawalConfirmationProps {
  onDone: (account: Account) => void;
  onCancel: () => void;
}

function WithdrawalConfirmation({ onDone, onCancel }: WithdrawalConfirmationProps) {
  const headingId = useId();
  const [confirmed, setConfirmed] = useState(false);
  const impact = useQuery({
    queryKey: WITHDRAWAL_IMPACT_QUERY_KEY,
    queryFn: fetchWithdrawalImpact,
    staleTime: 0,
  });
  const withdraw = useMutation({
    mutationFn: () => withdrawConsent(confirmed),
    onSuccess: onDone,
  });

  return (
    <div
      role="dialog"
      aria-labelledby={headingId}
      className="border-danger/30 bg-danger-soft space-y-4 rounded-xl border p-5"
    >
      <h3 id={headingId} className="text-lg font-semibold">
        Withdraw consent?
      </h3>
      {impact.isPending && <p role="status">Checking what withdrawal would affect…</p>}
      {impact.isError && <FormAlert tone="error">{describeError(impact.error)}</FormAlert>}
      {impact.isSuccess && (
        <>
          <p>Withdrawing consent will have these effects:</p>
          <ul className="list-disc space-y-1 pl-5 text-sm">
            {impact.data.consequences.map((consequence) => (
              <li key={consequence}>{CONSEQUENCE_TEXT[consequence]}</li>
            ))}
          </ul>
          {Object.keys(impact.data.affected_records).length > 0 && (
            <ul aria-label="Records affected" className="space-y-1">
              {Object.entries(impact.data.affected_records).map(([kind, count]) => (
                <li key={kind}>{`${kind.replaceAll('_', ' ')}: ${String(count)}`}</li>
              ))}
            </ul>
          )}
          <label className="flex items-start gap-2">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(event) => {
                setConfirmed(event.target.checked);
              }}
            />
            I understand these consequences and want to withdraw consent.
          </label>
        </>
      )}
      {withdraw.isError && <FormAlert tone="error">{describeError(withdraw.error)}</FormAlert>}
      <div className="flex gap-3">
        <button
          type="button"
          disabled={!confirmed || withdraw.isPending}
          onClick={() => {
            withdraw.mutate();
          }}
          className="bg-danger rounded-xl px-4 py-2 font-medium text-white disabled:opacity-60"
        >
          {withdraw.isPending ? 'Withdrawing…' : 'Withdraw consent'}
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="border-line bg-solid rounded-xl border px-4 py-2 font-medium"
        >
          Keep consent
        </button>
      </div>
    </div>
  );
}
