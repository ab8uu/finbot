// UC-09 steps 4-8: resolve by correcting the record, accept with a reason, or
// escalate. Escalating creates no case in this version (E2.7); the screen says
// so before the user chooses it. After a decision the user returns to the run.
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useId, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { ApiError } from '../../../shared/lib/http';
import { describeError, describeFieldProblem } from '../../../shared/lib/problemMessages';
import {
  acceptFinding,
  escalateFinding,
  resolveFinding,
  runQueryKey,
  type Correction,
  type FindingDetail,
  type RecordView,
} from '../api/reconciliationApi';
import { formatDay, formatMoney } from '../reconciliationWording';

const AMOUNT = /^-?\d{1,16}(\.\d{1,2})?$/;

function problemText(error: unknown): string {
  const field = error instanceof ApiError ? error.fieldProblems[0] : undefined;
  return field !== undefined ? describeFieldProblem(field) : describeError(error);
}

function AmountCorrection({
  record,
  onSave,
}: {
  record: RecordView;
  onSave: (c: Correction) => void;
}) {
  const inputId = useId();
  const [amount, setAmount] = useState(record.amount);
  const valid = AMOUNT.test(amount.trim());
  return (
    <div className="space-y-1">
      <label htmlFor={inputId} className="block font-medium">
        {`Corrected amount for the record of ${formatDay(record.record_date)}`}
      </label>
      <input
        id={inputId}
        value={amount}
        inputMode="decimal"
        onChange={(event) => {
          setAmount(event.target.value);
        }}
        className="w-48 rounded border border-gray-400 px-3 py-2"
      />
      <button
        type="button"
        className="ml-2 rounded border px-3 py-2"
        disabled={!valid}
        onClick={() => {
          onSave({ recordId: record.record_id, amount: amount.trim() });
        }}
      >
        Save correction and re-check
      </button>
    </div>
  );
}

function Resolve({ detail, onSave }: { detail: FindingDetail; onSave: (c: Correction) => void }) {
  const { finding, records } = detail;
  if (finding.finding_type === 'DUPLICATE') {
    return (
      <div className="space-y-2">
        <p>Remove the extra copy; the finding is then re-checked.</p>
        {records.slice(1).map((record) => (
          <button
            key={record.record_id}
            type="button"
            className="rounded border px-3 py-2"
            onClick={() => {
              onSave({ recordId: record.record_id, remove: true });
            }}
          >
            {`Remove the copy in row ${String(record.row_number)} (${formatMoney(record.amount)})`}
          </button>
        ))}
      </div>
    );
  }
  const record = records[0];
  return record === undefined ? null : <AmountCorrection record={record} onSave={onSave} />;
}

export function FindingDecision({ detail }: { detail: FindingDetail }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const reasonId = useId();
  const [reason, setReason] = useState('');
  const findingId = detail.finding.finding_id;
  const done = async () => {
    await queryClient.invalidateQueries({ queryKey: runQueryKey(detail.finding.run_id) });
    await navigate(`/reconciliation/${detail.finding.run_id}`);
  };
  const resolve = useMutation({
    mutationFn: (correction: Correction) => resolveFinding(findingId, correction),
    onSuccess: done,
  });
  const accept = useMutation({
    mutationFn: () => acceptFinding(findingId, reason),
    onSuccess: done,
  });
  const escalate = useMutation({ mutationFn: () => escalateFinding(findingId), onSuccess: done });
  const failed = [resolve, accept, escalate].find((mutation) => mutation.isError);

  return (
    <section aria-labelledby="decision-heading" className="space-y-6 rounded border p-4">
      <h2 id="decision-heading" className="text-xl font-semibold">
        Your decision
      </h2>
      {detail.finding.resolvable && (
        <div className="space-y-2">
          <h3 className="font-semibold">Resolve: correct the record</h3>
          <Resolve
            detail={detail}
            onSave={(correction) => {
              resolve.mutate(correction);
            }}
          />
        </div>
      )}
      <div className="space-y-2">
        <h3 className="font-semibold">Accept: the difference is expected</h3>
        <label htmlFor={reasonId} className="block">
          Why is it expected?
        </label>
        <textarea
          id={reasonId}
          value={reason}
          maxLength={1000}
          onChange={(event) => {
            setReason(event.target.value);
          }}
          className="w-full rounded border border-gray-400 px-3 py-2"
        />
        <button
          type="button"
          className="rounded border px-3 py-2"
          disabled={reason.trim() === '' || accept.isPending}
          onClick={() => {
            accept.mutate();
          }}
        >
          Accept with this reason
        </button>
      </div>
      <div className="space-y-2">
        <h3 className="font-semibold">Escalate</h3>
        <p className="text-sm text-gray-600">
          The finding is marked escalated and its summary is saved for a tax professional. In this
          version no professional is contacted and no case is opened.
        </p>
        <button
          type="button"
          className="rounded border px-3 py-2"
          disabled={escalate.isPending}
          onClick={() => {
            escalate.mutate();
          }}
        >
          Escalate this finding
        </button>
      </div>
      {failed !== undefined && <FormAlert tone="error">{problemText(failed.error)}</FormAlert>}
    </section>
  );
}
