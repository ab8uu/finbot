import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ChevronRight } from 'lucide-react';
import { useState } from 'react';

import {
  findingQueryKey,
  getFinding,
  runQueryKey,
  type Finding,
  type RunReport,
} from '../../features/reconciliation/api/reconciliationApi';
import { FindingDecision } from '../../features/reconciliation/components/FindingDecision';
import { FindingEvidence } from '../../features/reconciliation/components/FindingEvidence';
import {
  FINDING_TYPE_TEXT,
  formatDay,
  formatMoney,
  formatPeriod,
  RESOLUTION_TEXT,
  SEVERITY_TEXT,
} from '../../features/reconciliation/reconciliationWording';
import { Loading } from '../../shared/components/Loading';
import { describeError } from '../../shared/lib/problemMessages';

function FindingBody({ findingId, onDone }: { findingId: string; onDone: () => void }) {
  const detail = useQuery({
    queryKey: findingQueryKey(findingId),
    queryFn: () => getFinding(findingId),
  });
  if (detail.isPending) {
    return <Loading>Loading the comparison…</Loading>;
  }
  if (detail.isError) {
    return <p className="text-danger text-xs">{describeError(detail.error)}</p>;
  }
  const { finding } = detail.data;
  return (
    <div className="space-y-3">
      <FindingEvidence detail={detail.data} />
      {finding.resolution_status === 'OPEN' ? (
        <FindingDecision detail={detail.data} onDone={onDone} />
      ) : (
        <p className="text-ok text-xs">
          {`Decision recorded: ${RESOLUTION_TEXT[finding.resolution_status]}${finding.resolution_reason !== null ? ` - ${finding.resolution_reason}` : ''}.`}
        </p>
      )}
    </div>
  );
}

function FindingRow({ finding, runId }: { finding: Finding; runId: string }) {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const decided = finding.resolution_status !== 'OPEN';
  return (
    <li className="border-line rounded-xl border">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => {
          setOpen((current) => !current);
        }}
        className="hover:bg-raised flex w-full items-start gap-2 rounded-xl px-3 py-2 text-left"
      >
        <ChevronRight
          size={14}
          aria-hidden
          className={`mt-0.5 shrink-0 transition-transform ${open ? 'rotate-90' : ''}`}
        />
        <span className="min-w-0 flex-1">
          <span className="font-medium">
            {FINDING_TYPE_TEXT[finding.finding_type]}
            {finding.period !== null ? ` · ${formatPeriod(finding.period)}` : ''}
          </span>
          <span className="text-muted block text-xs">
            {finding.explanation ?? 'Open it to see the raw comparison.'}
          </span>
        </span>
        <span
          className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] ${decided ? 'bg-ok-soft text-ok' : 'bg-warn-soft text-warn'}`}
        >
          {decided ? RESOLUTION_TEXT[finding.resolution_status] : SEVERITY_TEXT[finding.severity]}
        </span>
      </button>
      {open && (
        <div className="border-line border-t px-3 py-3">
          <FindingBody
            findingId={finding.finding_id}
            onDone={() => {
              void queryClient.invalidateQueries({ queryKey: runQueryKey(runId) });
              void queryClient.invalidateQueries({ queryKey: findingQueryKey(finding.finding_id) });
            }}
          />
        </div>
      )}
    </li>
  );
}

export function RunDetails({ report }: { report: RunReport }) {
  const { run, findings, paired } = report;
  return (
    <>
      {findings.length > 0 && (
        <section className="space-y-2">
          <h4 className="text-xs font-semibold">Click a difference to compare and decide</h4>
          <ul className="space-y-2">
            {findings.map((finding) => (
              <FindingRow key={finding.finding_id} finding={finding} runId={run.run_id} />
            ))}
          </ul>
        </section>
      )}
      {paired.length > 0 && (
        <details>
          <summary className="text-muted hover:text-ink cursor-pointer text-xs font-medium">
            {`Matched months (${String(paired.length)})`}
          </summary>
          <ul className="mt-2 space-y-1 text-xs">
            {paired.map((month) => (
              <li key={`${month.document_id}:${month.period}`} className="flex gap-3">
                <span className="w-24 shrink-0">{formatPeriod(month.period)}</span>
                <span className="text-muted min-w-0 flex-1 truncate">
                  {month.record !== null
                    ? `${formatDay(month.record.record_date)} · ${month.record.description}`
                    : 'Record no longer available'}
                </span>
                <span className="tabular-nums">
                  {month.record !== null ? formatMoney(month.record.amount) : '-'}
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  );
}
