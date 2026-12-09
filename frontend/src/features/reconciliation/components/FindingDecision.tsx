import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useId, useState } from 'react';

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
        className="border-line bg-solid w-48 rounded-lg border px-2.5 py-1.5"
      />
      <button
        type="button"
        className="border-line bg-solid ml-2 rounded-lg border px-3 py-1.5 text-xs font-medium"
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
            className="border-line bg-solid hover:bg-raised rounded-lg border px-3 py-1.5 text-xs font-medium disabled:opacity-50"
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

export function FindingDecision({
  detail,
  onDone,
}: {
  detail: FindingDetail;
  onDone?: () => void;
}) {
  const queryClient = useQueryClient();
  const reasonId = useId();
  const [reason, setReason] = useState('');
  const findingId = detail.finding.finding_id;
  const done = async () => {
    await queryClient.invalidateQueries({ queryKey: runQueryKey(detail.finding.run_id) });
    onDone?.();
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
    <section
      aria-labelledby="decision-heading"
      className="border-line bg-raised/40 space-y-4 rounded-xl border p-3"
    >
      <h2 id="decision-heading" className="text-sm font-semibold">
        Your decision
      </h2>
      {detail.finding.resolvable && (
        <div className="space-y-2">
          <h3 className="text-xs font-semibold">Resolve: correct the record</h3>
          <Resolve
            detail={detail}
            onSave={(correction) => {
              resolve.mutate(correction);
            }}
          />
        </div>
      )}
      <div className="space-y-2">
        <h3 className="text-xs font-semibold">Accept: the difference is expected</h3>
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
          className="border-line bg-solid w-full rounded-lg border px-2.5 py-1.5 text-sm"
        />
        <button
          type="button"
          className="border-line bg-solid hover:bg-raised rounded-lg border px-3 py-1.5 text-xs font-medium disabled:opacity-50"
          disabled={reason.trim() === '' || accept.isPending}
          onClick={() => {
            accept.mutate();
          }}
        >
          Accept with this reason
        </button>
      </div>
      <div className="space-y-2">
        <h3 className="text-xs font-semibold">Escalate</h3>
        <p className="text-muted text-xs">
          The finding is marked escalated and its summary is saved for a tax professional. In this
          version no professional is contacted and no case is opened.
        </p>
        <button
          type="button"
          className="border-line bg-solid hover:bg-raised rounded-lg border px-3 py-1.5 text-xs font-medium disabled:opacity-50"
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
